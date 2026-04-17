# Tailscale + OpenClaw Remote Gateway Workflow

## Goal

이 문서는 홈랩 외부 접근용 단일 진입점 서버를 구성하는 기본 워크플로우를 정리한다.

목표는 다음과 같다.

- 외부에서는 Tailscale로만 홈랩에 접속
- 한 대의 Linux 서버가 subnet router 역할 수행
- 같은 서버에 OpenClaw control plane 배치
- OpenClaw는 `macmini-103` 의 LM Studio 로컬 모델 사용
- 다른 홈랩 서비스는 subnet route 또는 Tailscale Serve 를 통해 접근

## Recommended Placement

현재 인벤토리 기준 권장 서버는 `yklee-n5095` 이다.

이유:

- Ubuntu 24.04 기반으로 OpenClaw 권장 OS 조건과 잘 맞는다
- ARM 노드인 `dacpi` 보다 OpenClaw control plane 용도로 여유가 있다
- `plex` 는 이미 미디어 역할과 Tailscale 사용 이력이 있어 새 관제 역할을 섞지 않는 편이 안전하다
- `macmini-103` 은 추론 backend 로 분리하는 편이 자연스럽다

권장 역할 배치는 다음과 같다.

- `yklee-n5095`
  - Tailscale subnet router
  - Tailscale Serve 기반 OpenClaw 노출
  - OpenClaw control plane
- `macmini-103`
  - LM Studio local model server
- 나머지 홈랩 서버
  - 기존 LAN 주소 유지
  - Tailscale gateway 를 통해 원격 접근

## Why This Topology

이 구성은 "모델 서버"와 "관제 서버"를 분리한다.

- OpenClaw는 비교적 가벼운 Node.js 기반 control plane 으로 운용
- 실제 추론은 맥미니의 LM Studio 가 담당
- 외부 사용자는 인터넷에 직접 노출된 웹 서비스 대신 Tailscale tailnet 을 통해서만 진입
- OpenClaw UI는 `tailscale serve` 로 tailnet 내부에만 노출하고, 백엔드는 localhost 로 유지

이렇게 하면 OpenClaw 포트를 LAN 또는 공인망에 직접 여는 것보다 안전하다.

## Current Constraints

현재 기준 확인된 제약은 다음과 같다.

- `macmini-103` 은 아직 SSH 온보딩 전 draft 상태다
- LM Studio 설치와 모델 다운로드는 완료되었지만, 원격 API는 아직 재검증이 필요하다
- 따라서 이번 워크플로우는 "gateway 준비"와 "LM Studio 확인 후 연결"의 두 단계로 보는 것이 맞다

## External Access Model

권장 방식은 다음 두 가지를 함께 쓰는 것이다.

### 1. Subnet Routing

`yklee-n5095` 가 `192.168.0.0/24` 를 광고한다.

이렇게 하면 외부의 Tailscale 클라이언트에서:

- `192.168.0.x` 대역 서버의 SSH
- 내부 웹 UI
- 앱 포트

에 직접 접근할 수 있다.

이 경로는 Tailscale admin console 에서 광고된 route 승인 절차가 필요하다.

### 2. Tailscale Serve For OpenClaw

OpenClaw는 gateway 서버의 localhost 에만 바인딩하고, 접근은 Tailscale Serve 로 공개한다.

즉 구조는 다음과 같다.

```text
remote laptop
  -> tailnet HTTPS URL
  -> tailscale serve on yklee-n5095
  -> http://127.0.0.1:3000
  -> OpenClaw
  -> LM Studio on macmini-103
```

## LM Studio Integration

LM Studio 공식 문서 기준:

- local API server 는 localhost 또는 local network 로 서빙 가능
- "Serve on Local Network" 를 켜면 다른 LAN 장치에서 접근 가능
- OpenAI-compatible endpoint 로 `/v1/models` 조회 가능

따라서 OpenClaw 연동 전에 최소한 다음을 확인해야 한다.

1. `macmini-103` 에서 LM Studio local server 실행
2. "Serve on Local Network" 활성화
3. `yklee-n5095` 에서 `http://192.168.0.101:1234/v1/models` 응답 확인
4. 실제 모델 식별자 기록

## Implementation Files

이 저장소에는 다음 반복 실행 자산을 추가한다.

- [inventory/remote_gateway.example.yml](/Users/yklee/repos/server_manager/inventory/remote_gateway.example.yml)
- [playbooks/recurring/tailscale_subnet_router.yml](/Users/yklee/repos/server_manager/playbooks/recurring/tailscale_subnet_router.yml)
- [playbooks/recurring/openclaw_gateway_host_prereqs.yml](/Users/yklee/repos/server_manager/playbooks/recurring/openclaw_gateway_host_prereqs.yml)
- [playbooks/recurring/tailscale_serve_openclaw.yml](/Users/yklee/repos/server_manager/playbooks/recurring/tailscale_serve_openclaw.yml)
- [playbooks/recurring/remote_gateway_stack.yml](/Users/yklee/repos/server_manager/playbooks/recurring/remote_gateway_stack.yml)

## Rollout Order

### Phase 1. Prepare private variables

```bash
cp inventory/remote_gateway.example.yml inventory/remote_gateway.private.yml
```

채워야 할 값:

- `tailscale_auth_key`
- 실제 tailnet tagging 정책
- 실제 gateway hostname
- LM Studio endpoint와 모델명

### Phase 2. Build or refresh inventory

```bash
python3 scripts/build_inventory.py \
  --input server_list.json \
  --output inventory/servers.private.json

python3 scripts/export_ansible_inventory.py \
  --inventory inventory/servers.private.json \
  --output inventory/ansible_hosts.private.yml
```

### Phase 3. Apply gateway stack

```bash
ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/remote_gateway_stack.yml \
  -e @inventory/remote_gateway.private.yml
```

또는 개별 실행:

```bash
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/tailscale_subnet_router.yml -e @inventory/remote_gateway.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/openclaw_gateway_host_prereqs.yml -e @inventory/remote_gateway.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/tailscale_serve_openclaw.yml -e @inventory/remote_gateway.private.yml
```

## Manual Checkpoints After Apply

Ansible 적용 후 다음 수동 점검이 남는다.

1. Tailscale admin console 에서 subnet route 승인
2. 클라이언트 단에서 route acceptance 확인
3. `tailscale serve status` 로 OpenClaw serve URL 확인
4. `macmini-103` 에서 LM Studio server 실행 및 network serve 확인
5. `yklee-n5095` 에서 `/v1/models` 응답 검증
6. OpenClaw onboarding 에서 LM Studio OpenAI-compatible provider 연결

## OpenClaw Configuration Note

OpenClaw 공식 문서에는 설정 파일 명과 예시 스키마가 일부 페이지마다 다르게 보이는 부분이 있다.

현재 저장소에서는 이 불일치를 고려해:

- host 준비
- Node.js 22 + OpenClaw CLI 설치
- 비밀값 예시 파일 생성
- Tailscale 기반 노출 경로 구성

까지만 자동화한다.

실제 provider wiring 은 최신 OpenClaw 문서 기준으로 onboarding 단계에서 마무리하는 것이 안전하다.

## Recommended Next Command Sequence

실행 우선순위는 다음이 가장 현실적이다.

1. `inventory/remote_gateway.private.yml` 작성
2. gateway stack 적용
3. `macmini-103` 에서 LM Studio local server / local network serve 재확인
4. `yklee-n5095` 에서 `/v1/models` 호출
5. OpenClaw onboarding 마무리
6. 이후 필요 시 Gitea lab foundation 진행

## References

- [OpenClaw requirements](https://openclawdoc.com/docs/getting-started/requirements/)
- [OpenClaw installation](https://openclawdoc.com/docs/getting-started/installation/)
- [OpenClaw configuration](https://openclawdoc.com/docs/getting-started/configuration/)
- [OpenClaw environment variables](https://openclawdoc.com/docs/reference/environment-variables/)
- [Tailscale Linux install](https://tailscale.com/docs/install/linux)
- [Tailscale route injection](https://tailscale.com/docs/reference/route-injection)
- [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve)
- [LM Studio local server](https://lmstudio.ai/docs/developer/core)
- [LM Studio serve on local network](https://lmstudio.ai/docs/developer/core/server/serve-on-network)
- [LM Studio OpenAI-compatible model listing](https://lmstudio.ai/docs/developer/openai-compat/models)

