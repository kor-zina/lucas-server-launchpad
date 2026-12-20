set dotenv-load

default:
    @just --list

init:
    git submodule update --init --recursive
    test -e .env || cp .env.example .env

up:
    docker compose up --build --wait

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
