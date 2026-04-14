# macOS LLM Backend Onboarding Checklist

## Goal

이 문서는 `macmini-103` 같은 macOS 호스트를 OpenClaw용 LLM inference backend로 온보딩할 때 필요한 최소 준비 항목을 정리한다.

현재 기준 대상:

- `macmini-103`
- primary known IP: `192.168.0.101`
- additional known IP: `192.168.0.103`
- intended role: `llm_backend`

## Intended Topology

- `OpenClaw control plane candidate`
  - currently `yklee-n5095` or deferred
  - reverse proxy
  - optional workflow orchestration
- `macmini-103`
  - local LLM runtime
  - model storage
  - OpenAI-compatible or equivalent inference API
  - multi-network macOS host with at least two observed IPs

즉 OpenClaw는 UI와 오케스트레이션을 맡고, 실제 추론은 맥미니가 맡는다.

## Pre-Onboarding Checks

다음 항목이 먼저 준비되어야 한다.

1. SSH 활성화
   - macOS `Remote Login` 활성화
   - 접속용 사용자 계정 결정
2. 내부망 접근 정책 확인
   - OpenClaw control plane 후보에서 `macmini-103` 의 LLM API 포트 접근 가능
   - 외부 인터넷 노출은 초기 단계에서 비활성 유지 권장
3. LLM runtime 확인
   - 현재 기준: `LM Studio`
   - 향후 대체 여부가 없다면 LM Studio를 기준 runtime으로 본다
4. 모델 보유 상태 확인
   - 사용할 모델 이름
   - 모델 크기
   - 추론 시 메모리 사용량
5. API 인증 방식 결정
   - API key
   - reverse proxy basic auth
   - 내부망 전용 allowlist

## Current Known State

사용자 제공 정보 기준 현재 확인된 상태:

- LM Studio 설치 완료
- 모델 다운로드 완료
- local network 옵션 변경을 시도함
- 다만 아직 외부 호스트에서 API 응답은 확인되지 않음

이 상태에서 합리적으로 추정할 수 있는 점:

- API server 가 아직 시작되지 않았을 수 있다
- "Serve on Local Network" 설정이 저장되었더라도 실제 서버가 뜨지 않았을 수 있다
- 포트가 기본값 `1234` 가 아닐 수 있다
- 따라서 다른 서버에서 `macmini-103` 의 LM Studio API에 바로 붙지는 못할 가능성이 높다

이 추정은 LM Studio 공식 문서의 기본 동작 설명에 근거한다.
LM Studio는 Developer 탭에서 직접 서버를 시작하거나 `lms server start` 로 서버를 올릴 수 있고, 네트워크 노출은 "Serve on Local Network" 를 별도로 켜야 한다.

### Latest Verification Note

`2026-04-15` 기준 외부 호스트에서 아래를 재확인했다.

- `192.168.0.101:1234` 연결 실패
- `192.168.0.103:1234` 연결 실패
- `/v1/models` 응답 미확인

따라서 현재 문서 기준 판단은:

- LM Studio 설치와 모델 다운로드는 완료
- 그러나 remote-serving 상태는 아직 검증되지 않음

## Inventory Targets

온보딩 후 private inventory에 최소한 다음 값이 채워지면 좋다.

- login user
- SSH key auth state
- observed hostname
- macOS version
- Darwin kernel version
- Apple Silicon or Intel architecture
- LLM runtime name
- serving port
- model catalog summary
- backend API compatibility

## Recommended Runtime Metadata

인벤토리 또는 애플리케이션 인벤토리에 추후 반영할 권장 항목:

- runtime: `lm_studio`
- api_style: `openai_compatible`
- bind_address: internal IP or localhost + reverse proxy
- serving_port
- loaded_models
- default_model
- gpu_acceleration: `metal`

## Operational Checklist

### Phase 1. Access

1. Enable SSH on macOS
2. Register login user in inventory
3. Bootstrap SSH public key
4. Promote to key auth

### Phase 2. Probe

1. Gather macOS version
2. Gather architecture
3. Gather model name
4. Confirm LM Studio is installed
5. Confirm LM Studio local server is started
6. Confirm serving port is listening
7. Confirm whether the server is bound to localhost only or local network

### Phase 3. LLM Backend Validation

1. Start LM Studio local server from Developer tab or `lms server start`
2. Enable "Serve on Local Network" if OpenClaw runs on another host
3. From the OpenClaw control plane candidate, call the inference API
4. Verify auth or local-network access policy
5. Verify one small completion works
6. Verify target model list is discoverable

### Phase 4. OpenClaw Integration

1. Point OpenClaw provider config at `macmini-103`
2. Prefer LM Studio OpenAI-compatible endpoint
3. Use internal DNS or stable IP
4. Keep traffic inside LAN first
5. Record provider name and default model in docs

## Do Not Assume Yet

다음은 아직 확인된 사실이 아니다.

- SSH is enabled
- LM Studio server status
- model names
- API port
- API auth method
- Apple Silicon vs Intel

따라서 현재 `macmini-103` 은 draft 상태를 유지하는 것이 맞다.

## Next Practical Step

가장 현실적인 다음 단계:

1. macOS SSH 활성화
2. 접속 계정 제공
3. LM Studio Developer 탭에서 local server 활성화 여부 확인
4. "Serve on Local Network" 설정 확인
5. API 포트와 모델 식별자 확인
6. 이후 macOS 전용 probe workflow 추가
