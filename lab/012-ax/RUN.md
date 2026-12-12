# google/ax — hands-on

Result: does not work (in this sandbox) — ax CLI v0.4.0 (API v1alpha1), latest release tag v0.4.0

## Install

AX is a Go control plane for agent sandboxes. It runs on Kubernetes plus Agent Substrate, and its manifests use Kubernetes-style YAML. It is not a Python or npm library. The documented install is a shell installer that downloads a prebuilt binary:

```sh
curl -fsSL https://github.com/google/ax/releases/download/v0.4.0/install.sh -o dl/install.sh
AX_VERSION=v0.4.0 AX_INSTALL_DIR=$PWD/bin sh dl/install.sh
ax version        # ax version v0.4.0 (API v1alpha1)
```

The installer took 3 s, with a checksum check and digest-pinned images. The CLI is only a client. Running anything needs a cluster:

```sh
ax local start
# Error: no running container engine found on macOS: start OrbStack or Docker Desktop (>= 6 GiB RAM), or install and start Colima
```

`ax local start` builds a Kind cluster with Agent Substrate and ax-server. It needs rootful docker or podman with a Linux 6.8+ kernel and 4–6 GiB of RAM. There is no container engine here.

## Hello run

The smallest example in the docs is `examples/simple.yaml`: one Task that runs `echo $ENVIRONMENT` in the ax-runner image.

- `ax apply -f examples/simple.yaml` failed with `dial tcp 127.0.0.1:8080: connect: connection refused`. No ax-server was running.
- Attempt 1: run ax-server alone. It needs a PostgreSQL URL and a Substrate endpoint; there is no dev mode.
- Attempt 2: build from source and run the mock-Substrate unit tests. proxy.golang.org is blocked here, so the build stopped at its dependencies.

Nothing ran. The `Model` resource takes only `provider: google`, and `internal/model/client.go` sends Gemini `generateContent` requests. `baseURL` can be overridden but the format cannot, so AX's own model client cannot use the OpenAI-compatible endpoint. Code inside a Task could call it through a `Gateway` (not verified).

## Shared task

I wrote the design but could not run it. It is in `pipeline/glossary.yaml` (manifests) and `pipeline/run.sh` (driver).

- **Writer, Checker, Publisher**: one `Task` each, all binding one `Workspace` that holds `fixtures/existing.md` as a setup file. A `Gateway` lets the writer reach the model endpoint.
- **Order**: AX has no flow or "wait for completion" primitive, and the control plane does not read a command's exit status (`runner.md`). The driver orders steps and reads results with `ax ssh`.
- **Human gate**: new Tasks start `Suspended`, so the publisher waits until `ax resume`. The approval prompt is custom shell (`AUTO_APPROVE=1` skips it). Approval policies are only on the roadmap.
- **Handing over the draft**: per the docs, each Task gets its own sandbox and `/workspace`, so the draft does not reach the checker by itself. Not solved.

`out/roas.md` was not produced.

## Numbers

| Measure | Value |
|---|---|
| Install time (CLI only) | 3 s |
| Pipeline wall time | not measured (no cluster) |
| Model calls / tokens | 0 |
| Glue lines | 58 (46 YAML + 12 shell), not run; the per-step script is not written |
| Resume after kill | not tested. `ax suspend`/`ax resume` checkpoint the sandbox, per the docs |
| Human gate | custom code (suspend/resume makes a pause point; approval is a script) |

## What a team should know

1. AX is infrastructure, not an agent framework. It runs isolated, suspendable sandboxes at cluster scale. Your agent code goes in a container image; AX adds no roles, flows or prompts.
2. The footprint is heavy: a container engine, Kind, Agent Substrate and Postgres before any hello world. There is no dev mode, so it cannot run in a locked-down CI or sandbox.
3. Its model support is Gemini-only today (`provider: google`). OpenAI-compatible or local endpoints work only if your task code calls them directly.
4. Multi-step pipelines are left to you. There is no dependency or completion signal between Tasks, exit status is not reported back, and approvals are only planned. For a three-step glossary job, plain scripts are much smaller. AX's strengths are sandboxing, egress allow-lists with credential injection outside the sandbox, and checkpoint/resume of `/workspace`.
5. The project says it is in heavy development ("major breaking changes prior to a stable release"). The installer is good: one binary, a checksum check and digest-pinned images.
