# CI/CD для пяти сервисов в Kubernetes

Учебный DevOps-стенд на примере API интернет-магазина. GitLab CI запускает тесты, параллельно собирает пять Docker-образов через BuildKit, публикует их в GitLab Container Registry и разворачивает в Kubernetes. После выкладки smoke-тест вызывает `/summary` и проверяет ответы всех пяти сервисов.

**Цель по времени доставки:** сократить цикл «тесты → сборка → rollout → smoke-тест» с исходного ориентира 15–20 минут до ~2 минут. Для сравнения в CI доступны последовательный режим без кэша и параллельный режим с кэшем. Целевое время нужно подтвердить замерами в GitLab CI.

**Локальный прогон:** 44 секунды заняли параллельная сборка пяти образов, загрузка в kind, rollout и smoke-тест. Кластер был запущен заранее, базовый образ уже был загружен.

## Сервисы

| Сервис | Эндпоинт | Ответ |
| --- | --- | --- |
| `gateway` | `GET /summary` | Агрегирует ответы четырёх сервисов |
| `catalog` | `GET /products` | Каталог товаров |
| `inventory` | `GET /stock` | Остатки |
| `pricing` | `GET /prices` | Цены |
| `shipping` | `GET /rates` | Варианты доставки |

У каждого сервиса свой образ, Deployment, Service и эндпоинт `/health`. Gateway параллельно запрашивает четыре сервиса по их DNS-именам внутри кластера. В Kubernetes `/health` обслуживает readiness и liveness probes, а `/summary` проверяет весь маршрут.

## Как работает CI/CD

1. Merge request запускает unit-тесты. Push в ветку по умолчанию запускает тесты и сборку при включённом Container Registry.
2. `parallel:matrix` запускает отдельную сборку для каждого сервиса. Rootless BuildKit переиспользует слои из registry cache. Тег образа формируется из содержимого Dockerfile, общего Python-кода и данных конкретного сервиса. Изменение данных одного сервиса меняет тег только для него.
3. Deploy получает теги из артефактов сборки, подставляет их в Kustomize, применяет манифесты и ждёт завершения rollout. Deployment с прежним образом и прежней конфигурацией не перезапускается. GitLab запускает только одну выкладку на namespace одновременно.
4. Smoke-тест выполняется в Pod gateway и проверяет, что ответ `/summary` содержит данные всех четырёх внутренних API. В артефакте `delivery.env` записывается время от `kubectl apply` до успешной проверки.

Конфигурация находится в [`.gitlab-ci.yml`](.gitlab-ci.yml), скрипты в [`ci/`](ci/), манифесты в [`k8s/`](k8s/).

## Локальный запуск

Нужны Docker, kind и kubectl. Команды рассчитаны на Bash, на Windows подойдёт Git Bash.

```bash
git clone https://github.com/neponyaten/kubernetes-delivery-lab.git
cd kubernetes-delivery-lab
kind create cluster --name delivery-lab

(set -e
 for svc in gateway catalog inventory pricing shipping; do
   docker build --build-arg "SERVICE=$svc" -t "lab/$svc:local" .
 done)
kind load docker-image --name delivery-lab \
  lab/gateway:local lab/catalog:local lab/inventory:local lab/pricing:local lab/shipping:local

kubectl --context kind-delivery-lab apply -k k8s
sh ci/verify.sh --context kind-delivery-lab
```

Ответ gateway также можно посмотреть с компьютера. Выполни первую команду в одном терминале, вторую в другом.

```bash
kubectl --context kind-delivery-lab port-forward svc/gateway 8080:8080
curl --fail http://127.0.0.1:8080/summary
```

Unit-тесты без Docker запускаются командой `python -m unittest discover -s tests -v`.

## Подключение GitLab

1. Импортируй репозиторий с GitHub в GitLab и включи Container Registry. Подключи runner, поддерживающий rootless BuildKit. Для одновременного запуска всей матрицы нужно пять свободных слотов.
2. Подключи Kubernetes-кластер через GitLab Agent и укажи переменную CI/CD `KUBE_CONTEXT` в формате `group/project:agent-name`. По умолчанию используется namespace `delivery-lab`, его можно изменить переменной `KUBE_NAMESPACE`.
3. Создай namespace и Secret `gitlab-registry` типа `kubernetes.io/dockerconfigjson` с GitLab Deploy Token с правом `read_registry`. Secret создаётся в каждом namespace, где будет работать выкладка. Аккаунту агента нужны права на создание, чтение и изменение Deployments и Services, просмотр и отслеживание Deployments, чтение и просмотр Pods, а также `get` и `create` на `pods/exec` для smoke-теста.
4. В GitLab включи **Prevent outdated deployment jobs**, чтобы более старый запуск не мог перезаписать свежую выкладку.

Справка по настройке [GitLab Agent](https://docs.gitlab.com/user/clusters/agent/ci_cd_workflow/) и [rootless BuildKit](https://docs.gitlab.com/ci/docker/using_buildkit/).

## Как измерить ускорение

В GitLab открой **Build → Pipelines → New pipeline** и запусти оба режима на одном SHA ветки по умолчанию.

| `DELIVERY_MODE` | Что измеряем |
| --- | --- |
| `baseline` | Пять последовательных сборок без registry cache, затем rollout и smoke-тест |
| `optimized` | Пять параллельных сборок с registry cache, затем rollout и smoke-тест |

Для замера используй одинаковые runner и кластер, предварительно прогрей кэш режима `optimized` и выдели каждому прогону одинаково подготовленный пустой namespace. Сделай несколько прогонов, зафиксируй медиану длительности pipeline в GitLab, время ожидания runner и `DELIVERY_SECONDS` из артефактов. В README можно будет добавить таблицу с SHA, временем и ссылками на pipeline.
