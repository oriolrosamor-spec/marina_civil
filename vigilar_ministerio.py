import hashlib, os, pathlib, requests, urllib3
from bs4 import BeautifulSoup

urllib3.disable_warnings()

URL = (
    "https://www.transportes" + ".gob.es/"
    "informacion-para-el-ciudadano/empleo-publico/procesos-selectivos/"
    "convocatorias-2026/personal-funcionario/"
    "cuerpo-especial-facultativo-marina-civil-tl-otp-24-25-26-pi-oep-2025"
)
STATE_FILE = pathlib.Path("estado_ministerio.txt")

cabeceras = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9",
}

print("Consultando:", URL)
resp = requests.get(URL, timeout=30, headers=cabeceras, verify=False)
print("HTTP status Ministerio:", resp.status_code)
resp.raise_for_status()

soup = BeautifulSoup(resp.text, "html.parser")
main = soup.find("main") or soup.body
texto_limpio = "\n".join(line.strip() for line in main.get_text("\n").splitlines() if line.strip())

enlaces = []
for a in main.find_all("a", href=True):
    txt = " ".join(a.get_text().split())
    href = a["href"]
    if txt:
        enlaces.append(f"- {txt}: {href}")

contenido_actual = texto_limpio + "\n\n--- ENLACES DETECTADOS ---\n" + "\n".join(enlaces)
hash_actual = hashlib.sha256(contenido_actual.encode("utf-8")).hexdigest()

anterior = STATE_FILE.read_text(encoding="utf-8").strip() if STATE_FILE.exists() else ""

if not anterior:
    STATE_FILE.write_text(hash_actual, encoding="utf-8")
    print("Estado inicial guardado correctamente. Hash:", hash_actual[:12])
elif anterior != hash_actual:
    STATE_FILE.write_text(hash_actual, encoding="utf-8")
    print("¡CAMBIO DETECTADO!")
    gh_token = os.environ.get("GITHUB_TOKEN")
    gh_repo = os.environ.get("GITHUB_REPOSITORY")
    if gh_token and gh_repo:
        api_issues = "https://api." + "github.com" + f"/repos/{gh_repo}/issues"
        r = requests.post(
            api_issues,
            headers={"Authorization": f"token {gh_token}", "Accept": "application/vnd.github.v3+json"},
            json={
                "title": "🚨 Novedad detectada en la web del Ministerio (Marina Civil)",
                "body": f"Se han detectado cambios en la ficha oficial del proceso selectivo:\n\n🔗 [Abrir ficha oficial]({URL})\n\nRevisa los nuevos documentos publicados y súbelos a tu web con tu Gestor Local (opción S)."
            }
        )
        print("Issue creado para aviso por email:", r.status_code)
else:
    print("Sin cambios en la web oficial.")
