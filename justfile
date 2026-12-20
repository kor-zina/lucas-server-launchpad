set dotenv-load

default:
    @just --list

init:
    git submodule update --init --recursive
    test -e .env || cp .env.example .env
    install -d -m 700 .auth
    @if ! test -f .auth/users.yaml; then printf '%s\n' 'Создайте первую учётную запись командой just user ИМЯ.'; fi

user username:
    install -d -m 700 .auth
    docker compose run --rm --no-deps --build --user "$(id -u):$(id -g)" -v "$PWD/.auth:/manage" backend python -m lucas.manage_users --file /manage/users.yaml {{ quote(username) }}

up:
    docker compose up --build --wait
    docker compose exec -T gateway nginx -s reload

down:
    docker compose down

restart:
    docker compose restart

build:
    docker compose build

logs:
    docker compose logs --follow

ps:
    docker compose ps

check:
    docker compose config --quiet
    curl --fail --silent --show-error --max-time 10 --output /dev/null "http://localhost:${GATEWAY_PORT:-8080}/"
    curl --fail --silent --show-error --max-time 10 "http://localhost:${GATEWAY_PORT:-8080}/api/health"
    @printf '\n'

submodules-status:
    git submodule status --recursive
