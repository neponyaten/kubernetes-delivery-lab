#!/bin/sh
set -eu

mkdir -p .ci-deploy
{
    cat <<'YAML'
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../k8s
patches:
  - target:
      kind: Deployment
      labelSelector: app.kubernetes.io/part-of=delivery-lab
    patch: |-
      - op: add
        path: /spec/template/spec/imagePullSecrets
        value:
          - name: gitlab-registry
images:
YAML
    for service in gateway catalog inventory pricing shipping; do
        tag=$(cat "image-refs/$service.tag")
        printf '  - name: lab/%s\n    newName: %s/%s\n    newTag: "%s"\n' \
            "$service" "$CI_REGISTRY_IMAGE" "$service" "$tag"
    done
} > .ci-deploy/kustomization.yaml

started_at=$(date +%s)
kubectl --context "$KUBE_CONTEXT" --namespace "$KUBE_NAMESPACE" apply -k .ci-deploy
sh ci/verify.sh --context "$KUBE_CONTEXT" --namespace "$KUBE_NAMESPACE"
printf 'DELIVERY_SECONDS=%s\n' "$(( $(date +%s) - started_at ))" | tee delivery.env
