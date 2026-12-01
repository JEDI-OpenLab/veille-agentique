#!/bin/bash
# Installe les deux bras du test A/B Moodle. A lancer une fois, depuis le compte des agents : sudo bash installer.sh
# Bras A : script de depot sous un compte systeme a part. Bras B : configuration de l'outil de Passepartout.
# Les jetons sont saisis ici, sans s'afficher. Rien n'est poste dans Moodle ; aucun horaire n'est active.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "A lancer avec sudo."; exit 1; }
ICI="$(cd "$(dirname "$0")" && pwd)"; AGENTS="${SUDO_USER:?a lancer avec sudo depuis le compte des agents}"; MAISON=$(getent passwd "$AGENTS" | cut -d: -f6)
URL="http://172.31.15.194/moodle"; COURS=2; FORUM_A=2; FORUM_B=3
read -rsp "Jeton du compte papn-depot (invisible) : " JA; echo
read -rsp "Jeton du compte papn-passepartout (invisible) : " JB; echo
id papn-moodle >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin papn-moodle
install -d -o root -g root -m 755 /opt/papn-moodle
install -o root -g root -m 644 "$ICI/moodle.py" /opt/papn-moodle/moodle.py
install -o root -g root -m 755 "$ICI/deposer.py" /opt/papn-moodle/deposer.py
install -d -o root -g papn-moodle -m 750 /etc/papn-moodle
install -d -o papn-moodle -g papn-moodle -m 700 /var/lib/papn-moodle
install -d -o "$AGENTS" -g papn-moodle -m 2750 /var/spool/papn-moodle
umask 077
printf '[moodle]\nurl = %s\njeton = %s\ncours = %s\nforum_cm = %s\n' "$URL" "$JA" "$COURS" "$FORUM_A" > /etc/papn-moodle/depot.ini
chown root:papn-moodle /etc/papn-moodle/depot.ini; chmod 640 /etc/papn-moodle/depot.ini
install -d -o "$AGENTS" -g "$AGENTS" -m 700 "$MAISON/.config/papn-passepartout"
printf '[moodle]\nurl = %s\njeton = %s\ncours = %s\nforums_permis = %s\n' "$URL" "$JB" "$COURS" "$FORUM_B" > "$MAISON/.config/papn-passepartout/passepartout.ini"
chown "$AGENTS:$AGENTS" "$MAISON/.config/papn-passepartout/passepartout.ini"; chmod 600 "$MAISON/.config/papn-passepartout/passepartout.ini"
unset JA JB; umask 022
cat > /etc/systemd/system/papn-depot.service <<'S'
[Unit]
Description=PAPN : depot de l'annonce de l'atelier dans le forum A (bras A, sans IA)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=papn-moodle
Group=papn-moodle
ExecStart=/usr/bin/python3 -I /opt/papn-moodle/deposer.py
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/var/lib/papn-moodle
S
cat > /etc/systemd/system/papn-depot.timer <<'S'
[Unit]
Description=PAPN : depot de l'atelier, le lundi a 16 h

[Timer]
OnCalendar=Mon 16:00:00 Europe/Paris
Persistent=false

[Install]
WantedBy=timers.target
S
systemctl daemon-reload
echo "Test des jetons :"
sudo -u papn-moodle python3 -I -c "import sys; sys.path.insert(0,'/opt/papn-moodle'); import moodle; c=moodle.charger('/etc/papn-moodle/depot.ini'); print('  bras A :', moodle.appel(c,'core_webservice_get_site_info')['username'], '|', [f['name'] for f in moodle.forums(c)])"
sudo -u "$AGENTS" python3 -I -c "import sys; sys.path.insert(0,'$ICI'); import moodle; c=moodle.charger('$MAISON/.config/papn-passepartout/passepartout.ini'); print('  bras B :', moodle.appel(c,'core_webservice_get_site_info')['username'], '|', [f['name'] for f in moodle.forums(c)])"
echo "Installe. Rien n'est poste, l'horaire n'est pas actif."
echo "Verifier sans poster : sudo -u papn-moodle python3 -I /opt/papn-moodle/deposer.py --essai"
