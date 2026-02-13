from flask import Flask, redirect, url_for, render_template_string, request, jsonify
import requests
import threading
import time

app = Flask(__name__)

luces_controladas = []  # liste des contrôleurs ajoutés


class SemaforoController:
    def __init__(self, ip, id_unico):
        self.ip = ip
        if not self.ip.startswith("http"):
            self.ip = f"http://{self.ip}:5000"

        self.id = id_unico
        self.mode = "OFF"
        self.hilo = None  # thread

        # Mappage codes capteur -> couleur
        self.MAP_RED = "1"
        self.MAP_GREEN = "3"
        self.MAP_YELLOW = "2"

    def ciclo_automatico(self, t_rojo, t_amarillo, t_verde):
        """Boucle automatique tant que le mode reste 'AUTOMÁTICO'."""
        while self.mode == "AUTOMÁTICO":
            try:
                requests.get(f"{self.ip}/immediate/red", timeout=0.5)
                for _ in range(t_rojo * 2):
                    if self.mode != "AUTOMÁTICO":
                        return
                    time.sleep(0.5)

                requests.get(f"{self.ip}/immediate/green", timeout=0.5)
                for _ in range(t_verde * 2):
                    if self.mode != "AUTOMÁTICO":
                        return
                    time.sleep(0.5)

                requests.get(f"{self.ip}/immediate/yellow", timeout=0.5)
                for _ in range(t_amarillo * 2):
                    if self.mode != "AUTOMÁTICO":
                        return
                    time.sleep(0.5)
            except:
                print(f"Erreur de connexion au feu ID {self.id}")
                break

    def get_status(self):
        """Interroge l’état réel (capteur) du feu."""
        try:
            r = requests.get(f"{self.ip}/status", timeout=0.3)
            code = r.text.strip()

            if code == self.MAP_RED:
                return "RED"
            if code == self.MAP_GREEN:
                return "GREEN"
            if code == self.MAP_YELLOW:
                return "YELLOW"

            # compatibilité texte
            s = code.lower()
            if "red" in s:
                return "RED"
            if "green" in s:
                return "GREEN"
            if "yellow" in s:
                return "YELLOW"

            return "OFF"
        except:
            return "OFFLINE"

    def set_manual(self, color):
        self.mode = "MANUAL"
        time.sleep(0.1)
        try:
            requests.get(f"{self.ip}/immediate/{color}", timeout=0.5)
        except:
            pass

    def set_auto(self, r, y, g):
        self.mode = "OFF"
        time.sleep(0.2)  # “nettoyage”
        self.mode = "AUTOMÁTICO"
        self.hilo = threading.Thread(target=self.ciclo_automatico, args=(r, y, g))
        self.hilo.daemon = True
        self.hilo.start()

    def set_off(self):
        self.mode = "OFF"
        time.sleep(0.1)
        try:
            requests.get(f"{self.ip}/immediate/off", timeout=0.5)
        except:
            pass


# =======================
#  HTML + CSS + JS (FR)
# =======================

HTML = """
<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <title>Centre de Contrôle — Frutiger Aero</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    :root{
      --sky1:#bfe9ff;
      --sky2:#7fd8ff;
      --mint:#a6ffd1;
      --glass-border: rgba(255,255,255,0.45);
      --text-strong:#0b2a3f;
    }

    body{
      margin:0;
      font-family: Segoe UI, Arial, sans-serif;
      background: linear-gradient(180deg,var(--sky1),var(--sky2));
      color: var(--text-strong);
    }

    /* Barre supérieure */
    .top-bar{
      position: sticky; top:0; z-index: 5;
      background: rgba(255,255,255,.65);
      backdrop-filter: blur(12px);
      padding: 18px 20px;
      text-align: center;
      border-bottom: 1px solid var(--glass-border);
    }
    .title{
      margin: 0 0 10px 0;
      font-weight: 800;
    }

    .add-form{
      display:flex; gap:10px; justify-content:center; flex-wrap:wrap;
    }
    .add-form input{
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid var(--glass-border);
      min-width: 240px;
      text-align: center;
      font-weight: 600;
    }
    .btn-add{
      padding: 10px 14px;
      border: none; border-radius: 10px;
      background: linear-gradient(180deg, var(--mint), #68ffe0);
      font-weight: 800; cursor: pointer;
    }

    /* Grille de cartes */
    .container{
      max-width: 1200px;
      margin: 18px auto 28px;
      padding: 0 16px;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px,1fr));
      gap: 18px;
    }
    .card{
      background: rgba(255,255,255,.65);
      border: 1px solid var(--glass-border);
      backdrop-filter: blur(10px);
      border-radius: 18px;
      padding: 16px;
    }
    .ip{
      margin: 6px 0 10px;
      color: #1c516b;
      font-weight: 700;
      font-size: 14px;
    }
    .mode{
      margin: 0 0 12px;
      font-weight: 800;
    }

    /* Feu visuel */
    .traffic{
      width: 110px; margin: 8px auto 12px; padding: 10px;
      background:#111; border-radius: 18px;
    }
    .lamp{
      width: 56px; height: 56px; margin: 10px auto; border-radius: 50%;
      background:#333;
    }
    .lamp.red.on{ background: #ff3b3b; }
    .lamp.yellow.on{ background: #ffd84d; }
    .lamp.green.on{ background: #33ff85; }

    /* Boutons */
    .btn{
      padding:10px; border:none; border-radius:10px; cursor:pointer; font-weight:800; margin:3px;
    }
    .btn-red{ background:#ff7373; }
    .btn-yellow{ background:#ffe16b; }
    .btn-green{ background:#7aff9c; }
    .btn-auto{ background:#6ac8ff; width:100%; margin-top:6px; }
    .btn-off{ background:#cdd6dd; width:100%; margin-top:6px; }
    .btn-del{ background:#ff5757; width:100%; margin-top:10px; color:#fff; }

    /* Bouton audio */
    .audio-toggle{
      position: fixed; right: 18px; bottom: 18px; z-index: 10;
      padding: 10px 14px; border-radius: 14px;
      background: rgba(255,255,255,.75); backdrop-filter: blur(10px);
      border: 1px solid #fff; cursor: pointer; font-weight: 800;
    }
    .audio-dot{
      width:10px; height:10px; border-radius:50%; display:inline-block; margin-right:6px;
    }
    .audio-on{ background:#18d26e; }
    .audio-off{ background:#ff5a5a; }
  </style>
</head>
<body>

  <!-- Audio de fond -->
  <audio id="bgm" loop preload="auto" autoplay muted>
    <source src="/static/bgm.mp3" type="audio/mpeg">
  </audio>
  <button id="audioToggle" class="audio-toggle" type="button" aria-pressed="false" aria-label="Activer/Désactiver la musique">
    <span id="audioDot" class="audio-dot audio-off"></span>
    <span id="audioLabel">Son : Off</span>
  </button>

  <!-- Barre supérieure -->
  <div class="top-bar">
    <h1 class="title">🚦 Centre de Contrôle Quanser — Frutiger Aero</h1>
    <form class="add-form" action="/add_light" method="POST">
      <label class="sr-only" for="ip">IP du feu</label>
      <input id="ip" name="ip" type="text" placeholder="Ex : 192.168.2.123" required>
      <button class="btn-add" type="submit">Ajouter un feu</button>
    </form>
  </div>

  <!-- Grille de cartes -->
  <div class="container">
    {% for light in lights %}
    <div class="card" id="card-{{ light.id }}">
      <h3>Feu — ID {{ light.id }}</h3>
      <div class="ip">{{ light.ip }}</div>
      <div class="mode">Mode : <span id="mode-{{ light.id }}">{{ light.mode }}</span></div>

      <div class="traffic" aria-label="Feu tricolore">
        <div id="led-red-{{ light.id }}" class="lamp red"></div>
        <div id="led-yellow-{{ light.id }}" class="lamp yellow"></div>
        <div id="led-green-{{ light.id }}" class="lamp green"></div>
      </div>

      <div>
        <a href="/control/{{ light.id }}/manual/red"><button class="btn btn-red" type="button">Rouge</button></a>
        <a href="/control/{{ light.id }}/manual/yellow"><button class="btn btn-yellow" type="button">Jaune</button></a>
        <a href="/control/{{ light.id }}/manual/green"><button class="btn btn-green" type="button">Vert</button></a>
      </div>

      <a href="/control/{{ light.id }}/auto"><button class="btn btn-auto" type="button">Automatique</button></a>
      <a href="/control/{{ light.id }}/off"><button class="btn btn-off" type="button">Éteindre</button></a>

      <!-- Supprimer -->
      <a href="/delete/{{ light.id }}"><button class="btn btn-del" type="button">Supprimer</button></a>
    </div>
    {% endfor %}
  </div>

  <script>
    // ----- Contrôle de la musique avec redémarrage à l’activation -----
    const audio = document.getElementById("bgm");
    const audioBtn = document.getElementById("audioToggle");
    const audioDot = document.getElementById("audioDot");
    const audioLbl = document.getElementById("audioLabel");

    function updateAudioUI(isOn){
      audioBtn.setAttribute("aria-pressed", isOn ? "true" : "false");
      audioLbl.textContent = isOn ? "Son : On" : "Son : Off";
      audioDot.className = "audio-dot " + (isOn ? "audio-on" : "audio-off");
    }

    // Essaie de démarrer silencieusement (politiques autoplay)
    (async () => {
      try { await audio.play(); } catch(e){}
      updateAudioUI(false); // au début : muet
    })();

    audioBtn.addEventListener("click", async () => {
      const turningOn = audio.muted === true;
      audio.muted = !turningOn;

      if (turningOn) {
        audio.currentTime = 0; // redémarrer la piste à chaque activation
      }

      try { await audio.play(); } catch(e){}
      updateAudioUI(turningOn);
    });

    // ----- Mise à jour des feux -----
    function updateAllLights() {
      fetch('/get_all_status')
        .then(r => r.json())
        .then(data => {
          data.forEach(light => {
            const mode = document.getElementById(`mode-${light.id}`);
            const r = document.getElementById(`led-red-${light.id}`);
            const y = document.getElementById(`led-yellow-${light.id}`);
            const g = document.getElementById(`led-green-${light.id}`);

            if (mode) mode.textContent = light.mode;

            [r,y,g].forEach(el => el && el.classList.remove("on"));
            if (light.active === "RED" && r) r.classList.add("on");
            if (light.active === "YELLOW" && y) y.classList.add("on");
            if (light.active === "GREEN" && g) g.classList.add("on");
          });
        })
        .catch(() => {});
    }

    setInterval(updateAllLights, 500);
    updateAllLights();
  </script>
</body>
</html>
"""


# ===========
#   ROUTES
# ===========

@app.route("/")
def index():
    return render_template_string(HTML, lights=luces_controladas)

@app.route("/add_light", methods=["POST"])
def add_light():
    ip = request.form["ip"]
    nuevo_id = len(luces_controladas)
    luces_controladas.append(SemaforoController(ip, nuevo_id))
    return redirect(url_for("index"))

@app.route("/delete/<int:lid>")
def delete_light(lid):
    global luces_controladas
    luces_controladas = [l for l in luces_controladas if l.id != lid]
    return redirect(url_for("index"))

@app.route("/control/<int:lid>/manual/<color>")
def manual(lid, color):
    for l in luces_controladas:
        if l.id == lid:
            l.set_manual(color)
    return redirect(url_for("index"))

@app.route("/control/<int:lid>/auto")
def auto(lid):
    for l in luces_controladas:
        if l.id == lid:
            l.set_auto(5, 2, 5)  # rouge, jaune, vert (secondes)
    return redirect(url_for("index"))

@app.route("/control/<int:lid>/off")
def off(lid):
    for l in luces_controladas:
        if l.id == lid:
            l.set_off()
    return redirect(url_for("index"))

@app.route("/get_all_status")
def get_all_status():
    data = []
    for luz in luces_controladas:
        data.append({
            "id": luz.id,
            "mode": luz.mode,
            "active": luz.get_status()
        })
    return jsonify(data)


if __name__ == "__main__":
    # Lancer le serveur Flask
    app.run(host="0.0.0.0", port=8000, debug=True)