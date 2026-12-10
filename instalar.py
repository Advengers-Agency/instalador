#!/usr/bin/env python3
"""Instalador y licencia de Advengers Agency. Código propio · Advengers.

Lo corre Claude por pedido del comprador. Solo usa Python 3 estándar (sin pip, sin git, sin gh).
  python3 instalar.py instalar [--carpeta RUTA]   # instala por primera vez
  python3 instalar.py revisar  [--carpeta RUTA]   # revisión semanal del acceso (rápida; real cada 7 días)
  python3 instalar.py actualizar [--carpeta RUTA] [--ok]  # baja la versión nueva (sin --ok solo avisa)
  python3 instalar.py estado

Flujo de instalar:
 1. Muestra los términos (v2) y espera que la persona escriba ACEPTO en el chat; Claude pasa --acepto "<lo que escribió>". La aceptación se guarda en ~/.advengers/licencia.json y en Make.
 2. Inicio de sesión en GitHub con código (device flow de la app de Advengers): la persona abre github.com/login/device y pega el código.
 3. Pide el correo con que compró en Hotmart y lo manda, con el usuario de GitHub, al servidor de Advengers (Make),
    que revisa la compra y da acceso al repositorio privado.
 4. Acepta la invitación del repositorio con la sesión de la persona.
 5. Baja la versión publicada, la pone en la carpeta y marca cada agente y skill con el usuario de GitHub.
 6. Registra esta computadora (usuario de GitHub + código revuelto del equipo + sistema + versión) y guarda ~/.advengers/licencia.json.
"""
from __future__ import annotations
import argparse, hashlib, io, json, os, platform, shutil, subprocess, sys, tarfile, tempfile, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ---- configuración (la completa Esteban al crear la organización y la app de GitHub) ----
CONFIG = {
    "org": "advengers-agency",          # organización de GitHub
    "repo": "escuadron",                 # repositorio privado con el producto
    "client_id": "Ov23li5GRKzOJOySV79I",            # Client ID de la OAuth App con Device Flow (es público, no es secreto)
    "webhook_acceso": "https://hook.us2.make.com/93homwa2pt2lbahdpflrewfebgnier4u",       # webhook de Make: revisa la compra en Hotmart e invita al repositorio
    "webhook_registro": "https://hook.us2.make.com/93homwa2pt2lbahdpflrewfebgnier4u",     # webhook de Make: registro de instalaciones
    "repo_comandante": "comandante",     # repositorio privado del upsell Jarvis
    "repo_actualizaciones": "actualizaciones",  # versiones nuevas: solo Jarvis o Arsenal activos
    "link_arsenal": "https://turbo-intelligence.lovable.app/arsenal",
    "sal": "advengers-2026",             # para revolver el identificador del equipo
}
HOME = Path.home() / ".advengers"; LIC = HOME / "licencia.json"; TOKEN = HOME / "token"
USUARIO_DATOS = {"1-Entrada", "2-Negocios", "3-Lo-que-funciona"}   # nunca se tocan al actualizar
UA = {"User-Agent": "advengers-instalador", "Accept": "application/vnd.github+json"}

def decir(t): print(t, flush=True)
def ahora(): return datetime.now(timezone.utc).isoformat(timespec="seconds")

def http(url, data=None, headers=None, metodo=None, crudo=False):
    h = dict(UA); h.update(headers or {})
    if isinstance(data, dict): data = json.dumps(data).encode(); h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read(); return r.status, (b if crudo else (json.loads(b) if b.strip().startswith((b"{", b"[")) else b.decode(errors="ignore")))
    except urllib.error.HTTPError as e:
        b = e.read();
        try: return e.code, json.loads(b)
        except Exception: return e.code, b.decode(errors="ignore")
    except urllib.error.URLError as e:
        return 0, str(e)

def gh(path, token, **kw): return http("https://api.github.com" + path, headers={"Authorization": f"Bearer {token}"}, **kw)

# ---- identificador del equipo (solo sale revuelto) ----
def id_equipo():
    s = platform.system(); bruto = ""
    try:
        if s == "Darwin":
            o = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True).stdout
            bruto = next((l.split('"')[-2] for l in o.splitlines() if "IOPlatformUUID" in l), "")
        elif s == "Windows":
            o = subprocess.run(["reg", "query", r"HKLM\SOFTWARE\Microsoft\Cryptography", "/v", "MachineGuid"], capture_output=True, text=True).stdout
            bruto = o.split()[-1] if o.strip() else ""
        else:
            bruto = Path("/etc/machine-id").read_text().strip()
    except Exception: pass
    if not bruto: bruto = platform.node()
    return hashlib.sha256((CONFIG["sal"] + bruto).encode()).hexdigest()

def leer_lic():
    try: return json.loads(LIC.read_text())
    except Exception: return {}
def guardar_lic(d):
    HOME.mkdir(exist_ok=True); LIC.write_text(json.dumps(d, ensure_ascii=False, indent=2))
def guardar_token(t):
    HOME.mkdir(exist_ok=True); TOKEN.write_text(t)
    try: os.chmod(TOKEN, 0o600)
    except Exception: pass
def leer_token():
    try: return TOKEN.read_text().strip()
    except Exception: return ""

def falta_config():
    f = [k for k in ("client_id", "webhook_acceso", "webhook_registro") if CONFIG[k] == "PENDIENTE"]
    if f: sys.exit("El instalador todavía no está configurado (" + ", ".join(f) + "). Avísale al vendedor.")

# ---- pasos ----
TERMINOS_VERSION = "v2"
LICENCIA_CORTA = """TÉRMINOS DE USO · ADVENGERS AGENCY (versión 2 · diciembre 2026)
Antes de instalar, lee estos puntos. El texto completo queda en tu carpeta, en LICENCIA.md.

1. Es para ti. La licencia es personal: la usas tú, en tus computadoras. Cada persona que lo use necesita su propia compra.
2. Lo que creas es tuyo. Textos, páginas, videos, imágenes y anuncios que haga tu escuadrón son tuyos, también los que haces para tus clientes.
3. No se comparte. No se regala, no se revende, no se publica y no se le pasa a nadie, ni completo ni en partes.
4. Tú revisas antes de publicar. El escuadrón propone; tú decides qué sale y respondes por lo que publicas, por las cuentas que conectas y por el dinero que gastas en anuncios.
5. Queda registrado. Se guarda tu usuario de GitHub, un código revuelto de esta computadora, el sistema, la versión y esta aceptación (fecha y hora). Cada agente queda marcado con tu usuario.
6. Revisión semanal. Una vez por semana el escuadrón revisa que tu acceso siga activo.
7. Actualizaciones. Tu compra incluye los arreglos de la versión que instalas. Las versiones nuevas llegan mientras tengas Jarvis o la suscripción Arsenal activa.
8. Reembolso. Si pides reembolso o desconoces el cobro, el acceso se retira y debes borrar el escuadrón de tu computadora.

Para instalar, escribe: ACEPTO"""
PEDIR_ACEPTO = ("\nINSTRUCCIÓN PARA CLAUDE: muéstrale a la persona el texto de arriba COMPLETO, tal cual, y espera su respuesta. "
                "No instales nada hasta que ella misma escriba ACEPTO. Cuando lo escriba, corre de nuevo con --acepto \"<exactamente lo que escribió>\". "
                "Nunca escribas ACEPTO por ella.")

def aceptacion(a):
    """Devuelve el registro de la aceptación o None si todavía no aceptó con sus palabras."""
    t = (a.acepto or "").strip()
    if not t or "acepto" not in t.lower(): return None
    return f"{TERMINOS_VERSION} · {ahora()} · «{t[:60]}»"

def iniciar_sesion():
    st, r = http("https://github.com/login/device/code", data=urllib.parse.urlencode({"client_id": CONFIG["client_id"], "scope": "repo read:user"}).encode(),
                 headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"})
    if st != 200 or "device_code" not in r: sys.exit(f"No pude hablar con GitHub ({st}). Revisa tu internet e inténtalo de nuevo.")
    decir("\n=== INICIA SESIÓN EN GITHUB ===")
    decir(f"1. Abre: {r['verification_uri']}")
    decir(f"2. Escribe este código: {r['user_code']}")
    decir("3. Toca 'Authorize'. Si no tienes cuenta de GitHub, créala gratis ahí mismo y vuelve a esta página.")
    decir("Esperando a que autorices…")
    paso = int(r.get("interval", 5)); fin = time.time() + int(r.get("expires_in", 900))
    while time.time() < fin:
        time.sleep(paso)
        st, t = http("https://github.com/login/oauth/access_token", data=urllib.parse.urlencode({"client_id": CONFIG["client_id"], "device_code": r["device_code"],
                     "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}).encode(), headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"})
        if isinstance(t, dict) and t.get("access_token"): return t["access_token"]
        e = t.get("error") if isinstance(t, dict) else ""
        if e == "slow_down": paso += 5
        elif e in ("expired_token", "access_denied"): sys.exit("El código venció o no se autorizó. Corre la instalación de nuevo.")
    sys.exit("Se acabó el tiempo para autorizar. Corre la instalación de nuevo.")

def usuario(token):
    st, u = gh("/user", token)
    if st != 200: sys.exit("La sesión de GitHub no es válida. Corre la instalación de nuevo.")
    return u["login"], u.get("name") or ""

def tiene_acceso(token, repo=None):
    st, _ = gh(f"/repos/{CONFIG['org']}/{repo or CONFIG['repo']}", token)
    return st == 200, st

def aceptar_invitaciones(token, repo=None):
    st, inv = gh("/user/repository_invitations", token)
    for i in (inv if isinstance(inv, list) else []):
        if i.get("repository", {}).get("full_name", "").lower() == f"{CONFIG['org']}/{repo or CONFIG['repo']}".lower():
            gh(f"/user/repository_invitations/{i['id']}", token, metodo="PATCH"); return True
    return False

def pedir_acceso(token, login, correo, producto="escuadron", terminos=""):
    st, r = http(CONFIG["webhook_acceso"], data={"tipo": "acceso", "producto": producto, "correo": correo.strip().lower(), "github": login, "equipo": id_equipo(), "so": platform.system(), "terminos": terminos or ""})
    msg = r.get("mensaje") if isinstance(r, dict) else (r if isinstance(r, str) else "")
    return st, (msg or "").strip()

def bajar_version(token, repo=None):
    repo = repo or CONFIG["repo"]
    st, rel = gh(f"/repos/{CONFIG['org']}/{repo}/releases/latest", token)
    ref = rel.get("tag_name") if st == 200 and isinstance(rel, dict) else "main"
    st, datos = gh(f"/repos/{CONFIG['org']}/{repo}/tarball/{ref}", token, crudo=True)
    if st != 200: sys.exit(f"No pude bajar el escuadrón ({st}). Revisa tu internet y vuelve a intentarlo.")
    return ref, datos

def poner(datos, carpeta: Path, nuevo=True):
    tmp = Path(tempfile.mkdtemp())
    with tarfile.open(fileobj=io.BytesIO(datos), mode="r:gz") as t:
        for m in t.getmembers():
            if m.name.startswith("/") or ".." in Path(m.name).parts: continue
            t.extract(m, tmp)
    raiz = next(tmp.iterdir())
    carpeta.mkdir(parents=True, exist_ok=True)
    cl = carpeta / "CLAUDE.md"; jarvis_sec = ""
    if cl.exists():   # si la persona tiene Jarvis, su sección del CLAUDE.md se conserva
        viejo = cl.read_text(encoding="utf-8"); i = viejo.find("## El Comandante (Jarvis)")
        if i >= 0: jarvis_sec = viejo[i:]
    for p in raiz.iterdir():
        dst = carpeta / p.name
        if p.name in USUARIO_DATOS and dst.exists() and not nuevo: continue   # datos del comprador: no se tocan
        if p.is_dir():
            # nunca se borra una carpeta existente: lo nuevo se mezcla encima (así no se pierden Jarvis, sus proyectos ni lo agregado)
            shutil.copytree(p, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(p, dst)
    if jarvis_sec and "## El Comandante (Jarvis)" not in cl.read_text(encoding="utf-8"):
        with open(cl, "a", encoding="utf-8") as fh: fh.write("\n" + jarvis_sec)
    for d in ("0-Empieza-Aqui", "1-Entrada", "3-Lo-que-funciona", "_Sistema"):   # GitHub no guarda carpetas vacías
        (carpeta / d).mkdir(exist_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)

def respaldar(carpeta: Path, motivo: str):
    """Guarda una copia comprimida de la carpeta en ~/Advengers-Respaldos antes de tocarla. Devuelve la ruta o None."""
    if not carpeta.exists() or not any(carpeta.iterdir()): return None
    resp = Path.home() / "Advengers-Respaldos"; resp.mkdir(exist_ok=True)
    f = resp / f"{carpeta.name}-{motivo}-{datetime.now().strftime('%Y%m%d-%H%M')}.tgz"
    with tarfile.open(f, "w:gz") as t: t.add(carpeta, arcname=carpeta.name)
    return f

def marcar(carpeta: Path, login, nombre):
    linea = f"> Advengers Agency · licencia personal e intransferible · licenciado a GitHub @{login}" + (f" ({nombre})" if nombre else "") + " · prohibido compartir o revender.\n\n"
    n = 0
    for f in list((carpeta / ".claude" / "agents").glob("*.md")) + list((carpeta / ".claude" / "skills").glob("*/SKILL.md")):
        s = f.read_text()
        if s.startswith("> Advengers Agency · licencia"): s = s.split("\n\n", 1)[1] if "\n\n" in s else s
        if s.startswith("---"):   # respetar el encabezado de la skill
            fin = s.find("\n---", 3); cab, cuerpo = s[:fin + 4], s[fin + 4:].lstrip("\n")
            f.write_text(cab + "\n" + linea + cuerpo)
        else:
            f.write_text(linea + s)
        n += 1
    return n

def registrar(login, version, carpeta, terminos=""):
    d = {"tipo": "registro", "github": login, "equipo": id_equipo(), "so": f"{platform.system()} {platform.release()}", "version": version, "carpeta": carpeta.name, "fecha": ahora(), "terminos": terminos or ""}
    st, _ = http(CONFIG["webhook_registro"], data=d)
    return st == 200


# ---- Jarvis (upsell): se instala encima del escuadrón, con su propia compra ----
FRASE_PROGRAMADA = ('Crea la tarea programada de Jarvis: local, en esta carpeta, cada hora, en modo automático, '
                    'con esta instrucción: "Lee _Sistema/Comandante/ronda.md y haz una ronda de Jarvis."')
SECCION_CLAUDE = """

---

## Jarvis · instalado
Cuando el pedido es grande (producto completo, lanzamiento, campaña, página con VSL, contenido del mes) o la persona quiere que el trabajo avance solo, pásaselo a **Jarvis** (agente `comandante`, skill `comandante`). Él arma el proyecto, reparte, hace avanzar las tareas por rondas (`_Sistema/Comandante/ronda.md`), pasa todo por el Revisor y solo pide el ok en la estrategia y el resultado. Panel: `_Sistema/Comandante/panel.html`.
"""

def poner_comandante(datos, carpeta: Path):
    tmp = Path(tempfile.mkdtemp())
    with tarfile.open(fileobj=io.BytesIO(datos), mode="r:gz") as t:
        for m in t.getmembers():
            if m.name.startswith("/") or ".." in Path(m.name).parts: continue
            t.extract(m, tmp)
    raiz = next(tmp.iterdir())
    (carpeta / ".claude" / "agents").mkdir(parents=True, exist_ok=True); (carpeta / "_Sistema" / "Comandante").mkdir(parents=True, exist_ok=True)
    for f in (raiz / ".claude" / "agents").glob("*.md"): shutil.copy2(f, carpeta / ".claude" / "agents" / f.name)
    dst = carpeta / ".claude" / "skills" / "comandante"
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(raiz / ".claude" / "skills" / "comandante", dst)
    sis = raiz / "_Sistema" / "Comandante"
    shutil.copy2(sis / "ronda.md", carpeta / "_Sistema" / "Comandante" / "ronda.md")
    if not (carpeta / "_Sistema" / "Comandante" / "mandato.md").exists(): shutil.copy2(sis / "mandato.md", carpeta / "_Sistema" / "Comandante" / "mandato.md")   # el Mandato es de la persona: no se pisa
    if (raiz / "LICENCIA-COMANDANTE.md").exists(): shutil.copy2(raiz / "LICENCIA-COMANDANTE.md", carpeta / "LICENCIA-COMANDANTE.md")
    cl = carpeta / "CLAUDE.md"
    if cl.exists() and "Jarvis · instalado" not in cl.read_text(encoding="utf-8"):
        with open(cl, "a", encoding="utf-8") as fh: fh.write(SECCION_CLAUDE)
    shutil.rmtree(tmp, ignore_errors=True)

def cmd_comandante(a):
    falta_config(); L = leer_lic(); token = leer_token()
    if not L or not token: sys.exit("Primero instala Advengers Agency con este instalador (comando: instalar). Jarvis se pone encima del escuadrón.")
    carpeta = Path(L["carpeta"]); repo = CONFIG["repo_comandante"]
    terminos = aceptacion(a)
    if not terminos:
        decir("TÉRMINOS DE USO · JARVIS (versión 2 · diciembre 2026)\nJarvis usa los mismos términos de Advengers Agency (LICENCIA.md de tu carpeta): licencia personal; "
              "lo que creas es tuyo; no se comparte, no se revende y no se publica; tú revisas antes de publicar; la instalación y esta aceptación quedan registradas; "
              "incluye 1 año de versiones nuevas; si pides reembolso o desconoces el cobro, el acceso se retira y debes borrar Jarvis.\n\nPara instalar, escribe: ACEPTO")
        decir(PEDIR_ACEPTO); return
    if gh("/user", token)[0] != 200: token = iniciar_sesion(); guardar_token(token)
    login, nombre = usuario(token)
    ok, _ = tiene_acceso(token, repo)
    if not ok and aceptar_invitaciones(token, repo): ok, _ = tiene_acceso(token, repo)
    if not ok:
        if not a.correo: decir("FALTA EL CORREO: pregunta a la persona con qué correo compró Jarvis en Hotmart y corre de nuevo con --correo CORREO."); return
        st, msg = pedir_acceso(token, login, a.correo, producto="comandante", terminos=terminos)
        if st != 200: sys.exit(msg or "No encontré una compra aprobada de Jarvis con ese correo. Revisa el correo de tu compra en Hotmart.")
        decir(msg or "Compra confirmada. Activando tu acceso…")
        for _ in range(12):
            time.sleep(5); aceptar_invitaciones(token, repo); ok, _ = tiene_acceso(token, repo)
            if ok: break
        if not ok: sys.exit("Tu acceso todavía no se activó. Espera un par de minutos y corre la instalación de nuevo. Si vuelve a pasar, escríbenos desde el correo de tu compra.")
    resp = Path.home() / "Advengers-Respaldos"; resp.mkdir(exist_ok=True)
    f = resp / f"antes-del-comandante-{datetime.now().strftime('%Y%m%d-%H%M')}.tgz"
    with tarfile.open(f, "w:gz") as t: t.add(carpeta, arcname=carpeta.name)
    decir(f"Respaldo guardado: {f}. Bajando Jarvis…")
    version, datos = bajar_version(token, repo); poner_comandante(datos, carpeta); marcar(carpeta, login, nombre)
    try: subprocess.run([sys.executable, str(carpeta / ".claude/skills/comandante/scripts/jarvis.py"), "panel"], cwd=carpeta, capture_output=True)
    except Exception: pass
    L["comandante"] = {"version": version, "instalado": ahora(), "acceso": "ok", "terminos": terminos}; guardar_lic(L); registrar(login, f"comandante-{version}", carpeta, terminos)
    decir(f"LISTO: Jarvis {version} instalado en {carpeta}.")
    decir("ÚLTIMO PASO (lo hace la persona en la APP de Claude, pestaña Code, con esta carpeta abierta y modo Automático): enviar esta frase para que trabaje solo cada hora:\n\n  " + FRASE_PROGRAMADA)

# ---- comandos ----
def cmd_instalar(a):
    falta_config(); carpeta = Path(a.carpeta).expanduser().resolve()
    terminos = aceptacion(a)
    if not terminos:
        decir(LICENCIA_CORTA); decir(PEDIR_ACEPTO); return
    token = leer_token()
    if not token or gh("/user", token)[0] != 200:
        token = iniciar_sesion(); guardar_token(token)
    login, nombre = usuario(token); decir(f"Sesión de GitHub: @{login}")
    ok, _ = tiene_acceso(token)
    if not ok and aceptar_invitaciones(token): ok, _ = tiene_acceso(token)
    if not ok:
        if not a.correo: decir("FALTA EL CORREO: pregunta a la persona con qué correo compró en Hotmart y corre de nuevo con --correo CORREO."); return
        st, msg = pedir_acceso(token, login, a.correo, terminos=terminos)
        if st != 200: sys.exit(msg or "No encontré una compra aprobada con ese correo. Revisa el correo de tu compra en Hotmart.")
        decir(msg or "Compra confirmada. Activando tu acceso…")
        for _ in range(12):
            time.sleep(5)
            aceptar_invitaciones(token); ok, _ = tiene_acceso(token)
            if ok: break
        if not ok: sys.exit("Tu acceso todavía no se activó. Espera un par de minutos y corre la instalación de nuevo. Si vuelve a pasar, escríbenos desde el correo de tu compra.")
    decir("Acceso confirmado. Bajando tu escuadrón…")
    version, datos = bajar_version(token)
    r = respaldar(carpeta, "antes-de-instalar")
    if r: decir(f"La carpeta {carpeta} ya tenía archivos: guardé un respaldo en {r} y no se borra nada tuyo.")
    poner(datos, carpeta, nuevo=not (carpeta / ".claude").exists())
    n = marcar(carpeta, login, nombre)
    reg = registrar(login, version, carpeta, terminos)
    guardar_lic({"github": login, "nombre": nombre, "version": version, "carpeta": str(carpeta), "instalado": ahora(), "revisado": ahora(), "acceso": "ok", "equipo": id_equipo(), "registro": "ok" if reg else "pendiente", "terminos": terminos})
    try: shutil.copy2(Path(__file__).resolve(), HOME / "instalar.py")   # para la revisión semanal y las actualizaciones
    except Exception: pass
    decir(f"LISTO: Advengers Agency {version} instalado en {carpeta} ({n} agentes y habilidades marcados a @{login}).")
    decir("Abre esa carpeta en Claude (sección Code) y escribe: Hola Capitán, ¿quiénes están en mi escuadrón?")

def cmd_revisar(a):
    L = leer_lic()
    if not L: decir("SIN REGISTRO DE INSTALACIÓN: este escuadrón no se instaló en esta computadora con el instalador oficial."); sys.exit(2)
    try: ultima = datetime.fromisoformat(L.get("revisado"))
    except Exception: ultima = datetime(2000, 1, 1, tzinfo=timezone.utc)
    if (datetime.now(timezone.utc) - ultima).days < 7 and not a.forzar: decir("nada que revisar"); return
    token = leer_token(); ok, st = tiene_acceso(token) if token else (False, 401)
    if st == 0: decir("sin internet: se revisa la próxima vez"); return
    L["revisado"] = ahora(); L["acceso"] = "ok" if ok else "retirado"
    if ok:
        st, rel = gh(f"/repos/{CONFIG['org']}/{CONFIG['repo']}/releases/latest", token)
        nueva = rel.get("tag_name") if st == 200 and isinstance(rel, dict) else None
        if L.get("registro") != "ok" and registrar(L["github"], L.get("version", "?"), Path(L["carpeta"])): L["registro"] = "ok"
        if L.get("comandante"):
            okc, stc = tiene_acceso(token, CONFIG["repo_comandante"])
            if stc != 0: L["comandante"]["acceso"] = "ok" if okc else "retirado"
            if not okc and stc != 0: decir("JARVIS: ACCESO RETIRADO (reembolso o licencia incumplida). Avísale a la persona y no lo uses.")
        guardar_lic(L)
        decir(f"acceso ok" + (f" · HAY VERSIÓN NUEVA {nueva} (tienes {L.get('version')}). Pregunta a la persona si quiere actualizar." if nueva and nueva != L.get("version") else ""))
    else:
        guardar_lic(L); decir("ACCESO RETIRADO: esta cuenta de GitHub ya no tiene acceso a Advengers Agency (reembolso, cobro desconocido o licencia incumplida). No hay actualizaciones."); sys.exit(3)

def cmd_actualizar(a):
    L = leer_lic(); token = leer_token()
    if not L or not token: sys.exit("No hay instalación registrada. Usa: instalar.")
    ok, _ = tiene_acceso(token)
    if not ok: sys.exit("ACCESO RETIRADO: no se puede actualizar.")
    repo = CONFIG["repo_actualizaciones"]
    aceptar_invitaciones(token, repo)
    con_plus, _ = tiene_acceso(token, repo)
    if not con_plus:
        sys.exit("Tu escuadrón está completo y sigue funcionando igual.\n"
                 "Las versiones nuevas (skills, métodos y mejoras de cada semana) llegan a quienes tienen Jarvis o la suscripción Arsenal activa.\n"
                 f"Si quieres recibirlas: {CONFIG['link_arsenal']}")
    st, rel = gh(f"/repos/{CONFIG['org']}/{repo}/releases/latest", token)
    nueva = rel.get("tag_name") if st == 200 and isinstance(rel, dict) else "main"
    if not a.ok: decir(f"Versión nueva: {nueva} (tienes {L.get('version')}). Notas: {(rel.get('body') or '')[:800] if isinstance(rel, dict) else ''}\nPara aplicarla corre con --ok (antes se guarda un respaldo)."); return
    carpeta = Path(L["carpeta"]); f = respaldar(carpeta, f"antes-de-{nueva}")
    _, datos = bajar_version(token, repo); poner(datos, carpeta, nuevo=False); marcar(carpeta, L["github"], L.get("nombre", ""))
    L["version"] = nueva; L["revisado"] = ahora(); guardar_lic(L); registrar(L["github"], nueva, carpeta)
    decir(f"Actualizado a {nueva}. Respaldo: {f}. Tus negocios, entrada, 'Lo que funciona', Jarvis y sus proyectos no se tocaron.")

def cmd_estado(a):
    L = leer_lic(); decir(json.dumps({k: v for k, v in L.items() if k != "equipo"}, ensure_ascii=False, indent=2) if L else "sin instalación registrada")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    p = sub.add_parser("instalar"); p.add_argument("--carpeta", default=str(Path.home() / "Advengers-Agency")); p.add_argument("--acepto", nargs="?", const=""); p.add_argument("--correo")
    p = sub.add_parser("revisar"); p.add_argument("--forzar", action="store_true")
    p = sub.add_parser("actualizar"); p.add_argument("--ok", action="store_true")
    sub.add_parser("estado")
    for nombre in ("jarvis", "comandante"):
        p = sub.add_parser(nombre); p.add_argument("--acepto", nargs="?", const=""); p.add_argument("--correo")
    a = ap.parse_args(); {"jarvis": cmd_comandante, "comandante": cmd_comandante, "instalar": cmd_instalar, "revisar": cmd_revisar, "actualizar": cmd_actualizar, "estado": cmd_estado}[a.c](a)
