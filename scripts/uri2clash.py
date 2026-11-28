# -*- coding: utf-8 -*-
"""uri2clash.py — 把多协议分享链接解析成结构化 Clash proxy 对象。
覆盖 ss(SIP002)/vmess/vless/trojan/hysteria2/hy2/ssr。
任何单条解析失败返回 None，绝不抛异常到调用方。
"""
import base64, json
from urllib.parse import urlsplit, parse_qs, unquote

def _b64(s):
    s = s.replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    return base64.b64decode(s)

def _b64s(s):
    try: return _b64(s).decode("utf-8", "replace")
    except Exception: return ""

def _qs(q):
    d = parse_qs(q, keep_blank_values=True)
    return {k: v[0] for k, v in d.items() if v}

def _int(v, default=0):
    try: return int(str(v).strip())
    except Exception: return default

def parse(uri):
    """返回 (proxy_dict, name) 或 None"""
    try:
        if not uri or "://" not in uri: return None
        scheme, rest = uri.split("://", 1)
        scheme = scheme.lower()
        if scheme in ("vmess", "vless"):
            return _vmess(scheme, rest)
        # 用 urlsplit，但 IPv6 未加括号会抛，捕获
        u = urlsplit(uri)
        q = _qs(u.query)
        name = unquote(u.fragment) or (q.get("remarks") or "") or (u.hostname or "node")
        if scheme == "ss":
            return _ss(u, q, name)
        if scheme in ("trojan",):
            return _trojan(u, q, name)
        if scheme in ("hysteria2", "hy2"):
            return _hy2(u, q, name)
        if scheme == "ssr":
            return _ssr(rest, name)
        if scheme == "hysteria":
            return _hysteria(u, q, name)
        return None
    except Exception:
        return None

def _ss(u, q, name):
    # 旧格式兼容：整个 method:pass@host:port 被 base64
    if "@" not in (u.netloc or ""):
        _full = _b64s(u.netloc or "")
        if "@" in _full:
            _cred, _, _hp = _full.partition("@")
            _cipher, _, _pw = _cred.partition(":")
            _host, _, _pt = _hp.rpartition(":")
            return ({"name":name,"type":"ss","server":_host,"port":_int(_pt,443) or 443,
                     "cipher":_cipher,"password":_pw}, name)
    # SIP002: userinfo = base64(method:password) 或明文 method:password
    ui = u.username or ""
    pw = ""
    try:
        dec = _b64s(ui)
        if ":" in dec: cipher, pw = dec.split(":", 1)
        else: cipher = ui; pw = _b64s(ui)
    except Exception:
        if ":" in ui: cipher, pw = ui.split(":", 1)
        else: return None
    port = _int(u.port, 0) or 443
    p = {"name": name, "type": "ss", "server": u.hostname or "", "port": port,
         "cipher": cipher, "password": pw}
    plugin = q.get("plugin", "")
    if plugin:
        parts = plugin.split(";")
        p["plugin"] = parts[0]
        if len(parts) > 1 and parts[1].startswith("obfs="):
            p["plugin-opts"] = {"mode": parts[1][5:]}
    return (p, name)

def _vmess(scheme, rest):
    if scheme == "vmess":
        j = json.loads(_b64s(rest))
        net = j.get("net", "tcp") or "tcp"
        p = {"name": j.get("ps") or "vmess", "type": "vmess",
             "server": str(j.get("add", "")), "port": _int(j.get("port"), 443),
             "uuid": str(j.get("id", "")), "aid": _int(j.get("aid"), 0),
             "alterId": _int(j.get("aid"), 0), "network": net,
             "cipher": "auto"}
        tls = str(j.get("tls", "")).lower()
        if tls == "tls":
            p["tls"] = True
            if j.get("sni"): p["servername"] = j["sni"]
            if str(j.get("skip-cert-verify", "")).lower() in ("true", "1"):
                p["skip-cert-verify"] = True
        if net == "ws":
            p["ws-opts"] = {"path": j.get("path", "/") or "/"}
            if j.get("host"): p["ws-opts"]["headers"] = {"Host": j["host"]}
        elif net == "grpc":
            p["grpc-opts"] = {"grpc-service-name": j.get("path", "")}
        elif net == "h2":
            p["h2-opts"] = {"host": [j.get("host", "")], "path": j.get("path", "/")}
        return (p, p["name"])
    else:  # vless
        # 兼容两种：vless://uuid@host:port 和 vless://base64(none:uuid)@host:port
        # 后者 userinfo 整体被 base64，@ 在编码串里，需先尝试解整个 userinfo
        u = urlsplit("vless://" + rest)
        ui = u.username or ""
        uuid = ui
        dec = _b64s(ui)
        if dec and "none:" in dec:
            uuid = dec.split(":", 1)[1]
        elif dec and "@" in dec:
            # 整个 netloc 被 base64: base64(uuid@host:port)
            full = dec
            if "@" in full:
                uuid, hp = full.split("@", 1)
                host, _, port = hp.rpartition(":")
                q = _qs(u.query)
                name = unquote(u.fragment) or q.get("remarks") or "vless"
                p = {"name": name, "type": "vless", "server": host,
                     "port": _int(port, 443), "uuid": uuid, "network": q.get("type", "tcp") or "tcp"}
                if q.get("tls") or q.get("security") == "tls":
                    p["tls"] = True
                    if q.get("sni") or q.get("peer"): p["servername"] = q.get("sni") or q.get("peer")
                return (p, name)
        q = _qs(u.query)
        name = unquote(u.fragment) or q.get("remarks") or "vless"
        net = q.get("type", "tcp") or "tcp"
        p = {"name": name, "type": "vless", "server": u.hostname or "",
             "port": _int(u.port, 443), "uuid": uuid, "network": net}
        if q.get("tls") in ("tls", "true") or q.get("security") == "tls":
            p["tls"] = True
            if q.get("sni") or q.get("peer"): p["servername"] = q.get("sni") or q.get("peer")
            if q.get("alpn"): p["alpn"] = q["alpn"].split(",")
        if net == "ws": p["ws-opts"] = {"path": q.get("path", "/") or "/"}
        elif net == "grpc": p["grpc-opts"] = {"grpc-service-name": q.get("path", "")}
        return (p, name)

def _trojan(u, q, name):
    p = {"name": name, "type": "trojan", "server": u.hostname or "",
         "port": _int(u.port, 443), "password": u.username or ""}
    if q.get("security") == "tls" or q.get("tls"):
        p["tls"] = True
        if q.get("sni"): p["servername"] = q["sni"]
        if q.get("alpn"): p["alpn"] = q["alpn"].split(",")
    net = q.get("type", "tcp")
    if net == "grpc": p["network"] = "grpc"; p["grpc-opts"] = {"grpc-service-name": q.get("path", "")}
    elif net == "ws": p["network"] = "ws"; p["ws-opts"] = {"path": q.get("path", "/")}
    return (p, name)

def _hy2(u, q, name):
    p = {"name": name, "type": "hysteria2", "server": u.hostname or "",
         "port": _int(u.port, 443), "password": unquote(u.username or ""),
         "obfs": q.get("obfs", "")}
    if q.get("sni"): p["sni"] = q["sni"]
    if q.get("insecure") in ("1", "true"): p["skip-cert-verify"] = True
    return (p, name)

def _hysteria(u, q, name):
    p = {"name": name, "type": "hysteria", "server": u.hostname or "",
         "port": _int(u.port, 443), "auth_str": unquote(u.username or ""),
         "up": q.get("up", "30 Mbps"), "down": q.get("down", "200 Mbps")}
    if q.get("sni"): p["sni"] = q["sni"]
    if q.get("insecure") in ("1", "true"): p["skip-cert-verify"] = True
    return (p, name)

def _ssr(rest, name):
    dec = _b64s(rest)
    main = dec.split("/")[0]
    parts = main.split(":")
    if len(parts) < 6: return None
    server, port, protocol, cipher, obfs, pw_b64 = parts[:6]
    p = {"name": name, "type": "ssr", "server": server, "port": _int(port, 443),
         "cipher": cipher, "password": _b64s(pw_b64), "protocol": protocol, "obfs": obfs}
    return (p, name)
