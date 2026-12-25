"""Local C2PA manifest check. No remote manifest downloads and no live revocation requests."""

import hashlib
import io
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
LISTS = {
    "manifest": (
        "C2PA-TRUST-LIST.pem",
        "95df1be27ad4a45f498855baadd2050de1e3e0aa04ed2a23fc3ff79c60fa4ca3",
    ),
    "tsa": (
        "C2PA-TSA-TRUST-LIST.pem",
        "619fc492f0784279d4b13894fadba0ff3c37b734e3d80e28e84774acd332b938",
    ),
}


def config():
    anchors = []
    for k, (name, h) in LISTS.items():
        buf = (BASE / "trust" / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(buf).hexdigest() != h:
            raise ValueError("Trust snapshot changed")
        anchors.append({"trust_kind": k, "trust_anchors": buf.decode("utf8")})
    return {
        "trust": {"anchors": anchors},
        "verify": {
            "verify_after_reading": True,
            "verify_trust": True,
            "verify_timestamp_trust": True,
            "ocsp_fetch": False,
            "remote_manifest_fetch": False,
        },
    }


def check_bytes(raw, mime):
    state = {
        "state": "unavailable",
        "issuer": None,
        "signature_integrity": None,
        "content_binding": None,
        "timestamp_trusted": None,
        "openai_issuer": False,
        "openai_ai_creation": False,
        "online_revocation": False,
        "summary": "无法验证内容凭证",
        "details": [],
    }
    try:
        import c2pa

        state["library"] = c2pa.__version__
        state["sdk"] = c2pa.sdk_version()
        if c2pa.__version__ != "0.39.2":
            raise ValueError("C2PA library version mismatch")
        try:
            with (
                c2pa.Context.from_dict(config()) as ctx,
                c2pa.Reader(mime, io.BytesIO(raw), context=ctx) as rd,
            ):
                info = json.loads(rd.json())
        except c2pa.C2paError.ManifestNotFound:
            state.update(state="not_found", summary="未找到内嵌 C2PA 凭证")
            return state
        store = info.get("manifests", {})
        active = store.get(info.get("active_manifest"))
        if not active:
            raise ValueError("No active manifest")
        flags = info["validation_results"]["activeManifest"]
        status = {
            k: sorted({v["code"] for v in flags.get(k, [])})
            for k in ["success", "failure", "informational"]
        }
        successes = status["success"]
        signed = "claimSignature.validated" in successes
        bound = any(
            c in successes
            for c in (
                "assertion.dataHash.match",
                "assertion.bmffHash.match",
                "assertion.boxesHash.match",
                "assertion.collectionHash.match",
            )
        )
        sign = active.get("signature_info", {})
        issuer = sign.get("issuer", "")
        actions = [
            a
            for record in active.get("assertions", [])
            if str(record.get("label", "")).startswith("c2pa.actions")
            for a in record.get("data", {}).get("actions", [])
        ]
        created = [a for a in actions if a.get("action") == "c2pa.created"]
        software = [a.get("softwareAgent") for a in created if a.get("softwareAgent")]
        model_names = [
            s.get("name") if isinstance(s, dict) else str(s) for s in software
        ]
        ai = any(
            str(a.get("digitalSourceType", "")).endswith("/trainedAlgorithmicMedia")
            for a in created
        )
        sdk_state = info.get("validation_state", "Unknown")
        state.update(
            sdk_state=sdk_state,
            issuer=issuer,
            common_name=sign.get("common_name"),
            signed_at=sign.get("time"),
            signature_integrity=signed,
            content_binding=bound,
            timestamp_trusted="timeStamp.trusted" in successes,
            actions=[a.get("action") for a in actions],
            creation_tools=model_names,
            algorithmic_creation=ai,
            codes=status,
            active_manifest=info["active_manifest"],
        )
        fail = set(status["failure"]) - {
            "signingCredential.untrusted",
            "timeStamp.untrusted",
        }
        if sdk_state == "Invalid" or fail:
            state.update(state="invalid", summary="凭证验证失败，不能采信来源")
        elif not signed or not bound:
            state.update(
                state="incomplete", summary="已发现凭证，未能同时核实签名与文件内容"
            )
        elif (
            sdk_state == "Trusted"
            and "signingCredential.trusted" in successes
            and "signingCredential.untrusted" not in status["failure"]
        ):
            is_openai = issuer.strip().casefold() in (
                "openai opco, llc",
                "openai, l.l.c.",
                "openai, llc",
                "openai",
            )
            state.update(
                state="trusted",
                summary="签名与文件内容匹配，签发链受本地信任列表认可",
                openai_issuer=is_openai,
                openai_ai_creation=is_openai and ai,
            )
        elif sdk_state in ("Valid", "Trusted"):
            state.update(
                state="valid_untrusted",
                summary="签名与文件内容匹配，签发链未获本地信任确认",
            )
        if "timeStamp.untrusted" in status["informational"] + status["failure"]:
            state["details"].append("时间戳签发链未获本地信任确认")
    except Exception as exc:  # noqa: BLE001 - isolate SDK failures from pixel scoring
        state.update(
            state="unavailable", summary="无法完成凭证验证", reason=type(exc).__name__
        )
    return state
