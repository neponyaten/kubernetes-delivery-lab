#!/bin/sh
set -eu

service=$1
case "$service" in
    gateway|catalog|inventory|pricing|shipping) ;;
    *) echo "Unknown service: $service" >&2; exit 1 ;;
esac

tag=$(sha256sum Dockerfile app/server.py "services/$service/service.json" | sha256sum | cut -d ' ' -f 1)
repository="$CI_REGISTRY_IMAGE/$service"

if [ "$DELIVERY_MODE" = "baseline" ]; then
    tag="$tag-$CI_PIPELINE_ID"
    set --
else
    set -- --import-cache "type=registry,ref=$repository:buildcache" \
        --export-cache "type=registry,ref=$repository:buildcache,mode=max"
fi

buildctl-daemonless.sh build \
    --frontend dockerfile.v0 \
    --local context=. \
    --local dockerfile=. \
    --opt "build-arg:SERVICE=$service" \
    --output "type=image,name=$repository:$tag,push=true" \
    "$@"

mkdir -p image-refs
printf '%s\n' "$tag" > "image-refs/$service.tag"
