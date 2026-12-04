#!/usr/bin/env bash
# Deploys public/ to https://guzerchuk.site/demo/pilates-makaenka/
exec "$(dirname "$0")/../deploy.sh" pilates-makaenka "$@"
