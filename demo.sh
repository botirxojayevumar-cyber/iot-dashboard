#!/bin/zsh
# Показ всех заданий в Терминале. Запуск:  ./demo.sh   (Enter — следующий шаг)
cd "${0:A:h}" || exit 1
source .venv/bin/activate
export PATH="/Applications/Docker.app/Contents/Resources/bin:/opt/homebrew/bin:/opt/homebrew/sbin:$PATH"

B=$'\e[1m'; G=$'\e[32m'; C=$'\e[36m'; Y=$'\e[33m'; N=$'\e[0m'
step() { clear; echo "${B}${G}== $1 ==${N}"; echo "${Y}$2${N}"; echo; }
run()  { echo "${C}\$ $*${N}"; eval "$@"; echo; }
pause(){ read "?${B}[Enter]${N} "; }
J='curl -s -u admin:admin localhost:8080/job/iot-dashboard'

if nc -z -G 2 192.168.232.253 1883 2>/dev/null; then BROKER=192.168.232.253; else BROKER=127.0.0.1; fi

step "Задание 1. Исследование MQTT" "Брокер $BROKER, топики arduino/thermo, distance, knob, movement, buttons"
run "python tools/mqtt_investigate.py --host $BROKER --seconds 12 --output docs/mqtt_report_live.md | tail -20"
run "head -40 docs/mqtt_report_live.md"
pause

step "Задание 2. База знаний RAG" "Документы базы знаний и поиск по ним (TF-IDF, косинусное сходство)"
run "ls agent/knowledge_base/"
run "python agent/agent.py search 'reconnect after broker connection lost'"
pause
run "python agent/agent.py search 'thread safe shared data lock' | head -12"
pause

step "Задание 3. Coding-агент" "Конфигурация агента, промпты, локальная модель Ollama"
run "grep -n -A22 '^CONFIG' agent/agent.py | head -30"
run "ls agent/prompts/"
run "head -12 agent/prompts/02_add_alerts.md"
run "ollama list"
pause

step "Задание 4. Flask-дашборд" "Сервис в Docker на порту 5080, JSON API"
run "curl -s localhost:5080/health; echo"
run "curl -s localhost:5080/api/status | python -m json.tool"
pause
step "Задание 4. Данные в реальном времени" "То же, что показывает веб-страница: опрос API раз в секунду"
run "python tools/live_view.py http://localhost:5080 15"
pause

step "Задание 4. Битое сообщение" "Некорректный JSON отбрасывается, счётчик invalid растёт, сервис работает"
run "curl -s localhost:5080/api/status | python -c 'import json,sys;print(\"invalid:\",json.load(sys.stdin)[\"messages\"][\"invalid\"])'"
run "mosquitto_pub -h 127.0.0.1 -t arduino/thermo -m '{this is not json'"
sleep 1
run "curl -s localhost:5080/api/status | python -c 'import json,sys;print(\"invalid:\",json.load(sys.stdin)[\"messages\"][\"invalid\"])'"
pause

step "Задание 4. Переподключение" "Останавливаю брокер, затем запускаю снова"
run "pkill -x mosquitto; sleep 4"
run "curl -s localhost:5080/api/status | python -c 'import json,sys;print(\"MQTT:\",json.load(sys.stdin)[\"mqtt\"][\"state\"])'"
run "mosquitto -p 1883 -d; sleep 6"
run "curl -s localhost:5080/api/status | python -c 'import json,sys;d=json.load(sys.stdin)[\"mqtt\"];print(\"MQTT:\",d[\"state\"],\" reconnects:\",d[\"reconnects\"])'"
pause

step "Задание 5. Unit-тесты" "pytest, без брокера и без Arduino"
run "pytest -v 2>&1 | tail -60"
pause

step "Задание 6. GitHub и Docker" ""
run "git remote -v | head -1"
run "git log --oneline -8"
run "cat Dockerfile"
pause
run "docker build -q -t iot-dashboard:demo ."
run "docker images | grep -E 'REPOSITORY|iot'"
run "docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'"
pause

step "Задание 7. Jenkins CI/CD" "Этапы pipeline и автоматический запуск по коммиту (pollSCM)"
run "grep -n 'stage(' Jenkinsfile"
run "grep -n -A2 'pollSCM' jenkins/casc.yaml"
run "$J/api/json?tree=builds%5Bnumber,result%5D | python -c 'import json,sys;[print(\"build #%s: %s\"%(b[\"number\"],b[\"result\"])) for b in json.load(sys.stdin)[\"builds\"][:6]]'"
pause
run "$J/lastBuild/consoleText | grep -E '^\\[Pipeline\\] \\{ \\(|passed|Finished' "
pause

step "Задание 8. Итог" "Arduino -> MQTT -> Flask (Docker) ; RAG + агент -> тесты -> git push -> Jenkins -> deploy -> verify
Живой запуск агента:  python agent/agent.py develop --prompt-file agent/prompts/02_add_alerts.md"
