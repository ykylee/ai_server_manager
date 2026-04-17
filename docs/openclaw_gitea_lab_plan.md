# OpenClaw + Gitea Lab Proposal

## Goal

이 문서는 현재 홈랩 서버 구성을 기준으로 다음 실험 환경의 1차 배치안을 정리한다.

- OpenClaw 원격 인터페이스
- Gitea Community 기반 HA 유사 구성 테스트
- PostgreSQL 백엔드
- Jenkins 기반 CI 테스트

이 문서는 "지금 있는 서버로 무엇을 어디에 우선 배치할지"를 빠르게 결정하기 위한 초안이다.

## Latest Review Summary

`2026-04-15` 기준 최신 검토 결과는 다음과 같다.

- `bazzite` 는 새 OS 설치 후 상태를 재평가 중이므로 현재 배치 후보에서 제외
- macOS 장비는 2대가 아니라 1대이며, `macmini-103` 이 `192.168.0.101` 과 `192.168.0.103` 두 주소를 가진다
- 기본 주소는 `192.168.0.101` 로 본다
- LM Studio 설치와 모델 다운로드는 완료되었으나, 원격 API는 아직 미확인이다
- 따라서 OpenClaw는 즉시 맥미니와 연동하는 단계가 아니라, 우선 control plane 후보만 정리해두는 상태다
- Gitea 랩은 여전히 `yklee-n5095 + deskpi cluster + dacpi` 조합이 가장 자연스럽다

## Current Fleet Snapshot

현재 서버 자원과 역할을 기준으로 보면 다음 특성이 중요하다.

- `yklee-n5095`
  - Intel Celeron N5095
  - 4 vCPU
  - 7.6 GiB RAM
  - 233G root
  - 가벼운 공용 서비스, 데이터 계층, 보조 컨트롤 플레인에 적합
- `deskpi1`~`deskpi6`
  - Raspberry Pi Compute Module 4
  - 4 vCPU
  - 3.7 GiB RAM
  - 각 노드에 `/srv/external_ssd` 477G xfs 마운트
  - 앱 노드, 러너, 보조 스토리지, 라이트급 서비스 테스트에 적합
- `dacpi`
  - Raspberry Pi 4 Model B
  - 4 vCPU
  - 7.6 GiB RAM
  - 라우팅, 프록시, 상태 점검, 경량 관리 노드에 적합
- `plex`
  - 성능은 충분하지만 현재 미디어 호스트이므로 실험성 워크로드와 혼합하지 않는 편이 안전
- `bazzite`
  - 조만간 다른 OS 설치 예정
  - 이번 배치안의 우선 후보에서 제외
- `macmini-103`
  - 초안 등록 상태
  - OpenClaw가 사용할 LLM inference backend 후보
  - primary IP는 `192.168.0.101`
  - 추가로 `192.168.0.103` 주소도 사용하는 것으로 관찰됨
  - 아직 SSH 온보딩 전이지만 설계상 중요한 역할을 가짐

## Product Constraints

### OpenClaw

OpenClaw 공식 문서 기준:

- Linux 또는 macOS 지원
- Node.js 20+, 권장 22 LTS
- 최소 2 GB RAM, 권장 4 GB+
- 원격 모드에서 게이트웨이 포트를 열 수 있고, 게이트웨이 토큰 기반 인증을 사용

즉 OpenClaw 자체는 무겁지 않지만, 브라우저 자동화, skill, 모델 호출, 로그 축적을 생각하면 너무 작은 ARM 노드보다는 여유 있는 x86 노드가 유리하다.

### Gitea Community HA Test

Gitea 공식 문서에서 확인되는 포인트:

- Gitea 자체는 소규모 환경에서 2 CPU / 1 GB RAM 수준으로도 가능
- 세션은 Redis 같은 외부 스토어를 쓸 수 있음
- queue 도 Redis 사용 가능
- Actions runner 는 별도 구성 가능
- 공식 HA 배포 가이드는 Enterprise 문서에 명시되어 있으며, 다중 앱 노드 + 외부 DB + Redis + 공유 스토리지를 요구

중요한 해석:

- Community Edition 으로도 "다중 앱 노드 실험"은 가능하겠지만
- 공식적으로 깔끔하게 문서화된 HA 가이드는 Enterprise 쪽에 더 가깝다
- 따라서 이번 목표는 "프로덕션급 완전 HA"보다는 "앱 노드 다중화 + 외부 상태 분리 + failover 동작 검증" 수준의 랩 구성으로 보는 것이 맞다

## Recommended Placement

### 1. OpenClaw Control Plane

우선 설치 권장 서버:

- `yklee-n5095`

이유:

- 외부 접속 단일 진입점을 같이 맡길 서버가 필요하다
- `yklee-n5095` 는 Ubuntu 24.04 기반으로 OpenClaw 요구사항과 잘 맞는다
- Tailscale subnet router 와 OpenClaw control plane 을 한 호스트에 묶기 가장 자연스럽다
- `plex`는 이미 미디어 역할이 있고 `dacpi` 는 ARM 기반이라 OpenClaw 1순위로는 덜 적합하다

권장 형태:

- OpenClaw 단일 노드
- 추론은 local runtime이 아니라 별도 LLM backend 사용
- `yklee-n5095` 에 Tailscale 설치
- `192.168.0.0/24` subnet route 광고
- OpenClaw 는 localhost 로만 바인딩
- 외부 노출은 public ingress 대신 `tailscale serve` 로 tailnet 내부에만 제공

### 1a. LLM Inference Backend

우선 설치 또는 정리 대상 서버:

- `macmini-103`

이유:

- 사용자 계획상 이미 macOS 쪽에 LLM 모델이 존재한다
- Apple Silicon 환경이라면 Metal 가속 이점을 활용할 가능성이 높다
- OpenClaw와 추론 런타임을 분리하면 오케스트레이션과 모델 서빙 역할이 깔끔하게 나뉜다

권장 형태:

- `macmini-103` 는 LM Studio 기반 inference backend 전용
- OpenClaw는 `yklee-n5095` 에 임시 배치하거나 별도 노드 확보 시 그쪽으로 이동
- 두 노드는 내부망 API로 연결
- 가능하면 LM Studio OpenAI-compatible endpoint 형태로 정리

현재 상태:

- `macmini-103` 은 inventory draft 상태
- `192.168.0.101` 은 같은 맥의 추가 네트워크 주소로 취급
- LM Studio 설치 및 모델 다운로드는 완료
- 다만 local server 시작 여부, network serve 여부, 모델 식별자, API 포트는 아직 미확인
- `2026-04-15` 시점에 `192.168.0.101:1234` 와 `192.168.0.103:1234` 모두 외부에서 연결되지 않았다
- 자세한 준비 항목은 `docs/macos_llm_backend_onboarding_checklist.md` 참고

LM Studio 공식 문서 기준:

- Developer 탭 또는 `lms server start` 로 API 서버를 시작해야 함
- 기본적으로 `localhost` 기준으로 동작할 수 있음
- 다른 서버에서 붙으려면 "Serve on Local Network" 옵션이 필요
- OpenAI-compatible endpoint 를 제공하며 기본 예시는 `http://localhost:1234/v1`

### 2. PostgreSQL

우선 설치 권장 서버:

- `yklee-n5095`

이유:

- PostgreSQL은 이번 랩에서 Gitea 상태 저장의 핵심
- 데이터 서비스는 OpenClaw/Jenkins와 분리하는 편이 좋다
- `yklee-n5095`는 메모리와 디스크 여유가 있고 현재 비어 있다
- x86_64 기반이라 추후 관리와 확장이 편하다

권장 역할:

- PostgreSQL 16 단일 노드
- 추후 필요 시 `pgbackrest` 또는 단순 WAL/SQL 백업 추가

### 3. Redis

명시적으로 요청하지는 않았지만 Gitea 다중 앱 노드 테스트에는 Redis를 같이 두는 편이 낫다.

우선 설치 권장 서버:

- `yklee-n5095`

이유:

- PostgreSQL과 함께 상태 계층을 한 곳에 두면 초기 랩 구성이 단순해진다
- 메모리 사용량도 현재 스케일에서는 감당 가능

주의:

- 이 경우 DB/Redis가 같은 노드에 있으므로 "상태 계층 HA"는 아니다
- 그러나 이번 단계의 목적이 HA 동작 테스트라면 앱 노드 다중화 검증에는 충분하다

### 4. Gitea Community HA Lab

우선 설치 권장 구조:

- Load Balancer: `dacpi`
- Gitea app node A: `deskpi1`
- Gitea app node B: `deskpi2`
- Shared repository / shared data storage: `deskpi3`
- PostgreSQL + Redis: `yklee-n5095`

이유:

- `deskpi` 클러스터를 활용하면 Gitea 앱 노드를 분리해서 띄우기 쉽다
- Gitea 자체는 비교적 가벼워서 CM4 4코어 / 3.7 GiB 환경에서도 충분히 실험 가능하다
- `dacpi`는 경량 LB/리버스프록시 역할에 적합하다
- 외장 SSD가 붙은 `deskpi3`를 공유 스토리지 실험용 NFS 서버로 쓰기 좋다

권장 저장 구조:

- `deskpi3:/srv/external_ssd/gitea-shared`
  - NFS export
  - `gitea repositories`
  - 필요 시 shared app data 일부

중요한 주의:

- 이 구조는 "진짜 HA"가 아니라 "앱 노드 HA 유사 테스트"에 가깝다
- `deskpi3` NFS 가 죽으면 공유 저장소가 같이 죽는다
- `yklee-n5095` PostgreSQL/Redis 가 죽으면 상태 계층도 같이 죽는다
- 그래도 다중 앱 노드, 세션 외부화, 프록시 failover, 업그레이드 순서 검증에는 매우 유용하다

### 5. Jenkins

우선 설치 권장 서버:

- 보류 또는 별도 x86 노드 확보 후 설치

이유:

- `bazzite` 가 후보에서 제외되었기 때문에 Jenkins 전용 컨트롤러 후보가 약해졌다
- `yklee-n5095` 에도 올릴 수는 있지만 OpenClaw/PostgreSQL/Redis까지 같이 몰리면 지나치게 집중된다
- 따라서 Jenkins는 우선 보류하거나, 별도 x86 노드 확보 후 설치하는 쪽이 안전하다

권장 형태:

- Jenkins controller: `deferred`
- 향후 build agents:
  - ARM 실험용: `deskpi4`~`deskpi6`
  - x86 일반 작업: `yklee-n5095`
  - macOS 작업: 추후 `macmini-103`

## Why This Layout Is Better Than Using Plex

`plex`는 CPU와 메모리가 충분하지만 이번 랩의 우선 배치 대상으로는 추천하지 않는다.

이유:

- 이미 미디어 역할이 있음
- 현재 브리핑 기준 `reboot required` 상태
- OpenClaw, Gitea, Jenkins 같은 실험성 워크로드를 섞으면 장애 분리가 어려워짐

따라서 `plex`는 이번 설계에서 예비 확장 노드로만 두는 편이 안전하다.

## Suggested Rollout Order

### Phase 1. Foundation

1. `yklee-n5095`에 PostgreSQL + Redis 설치
2. `dacpi`에 reverse proxy / load balancer 설치
3. `deskpi3`에 Gitea 공유 스토리지 경로 준비

### Phase 2. Gitea HA Lab

1. `deskpi1`에 Gitea app node 설치
2. `deskpi2`에 동일 버전 Gitea app node 설치
3. 두 노드 모두 외부 PostgreSQL + Redis + shared storage 사용
4. `dacpi`를 통해 단일 진입점 제공
5. repo push / UI 로그인 / 세션 유지 / 노드 장애 시나리오 테스트

### Phase 3. CI Layer

1. 우선 Gitea Actions runner 또는 lightweight CI부터 검토
2. 필요 시 `deskpi4`~`deskpi6`를 Jenkins agent 또는 Gitea Actions runner 로 등록
3. Jenkins는 별도 x86 노드 확보 후 controller 배치 재검토
4. Gitea webhook -> Jenkins 또는 Actions 파이프라인 연동 검토

### Phase 4. OpenClaw + LLM Backend

1. `yklee-n5095` 에 OpenClaw 임시 배치 여부 결정
2. `macmini-103` 에서 LM Studio local server 상태 확인
3. 필요 시 "Serve on Local Network" 활성화
4. OpenClaw control plane 후보에서 `macmini-103` 모델 API 호출 검증
5. 내부망 전용 접근으로 먼저 검증
6. reverse proxy + TLS + auth token 정리
7. 필요 시 Gitea / Jenkins 와 API 또는 webhook 연동 검토

## Recommended First Install Targets

지금 당장 하나씩 올리기 시작한다면 우선순위는 다음이 가장 무난하다.

1. `yklee-n5095`: PostgreSQL + Redis
2. `deskpi1`, `deskpi2`, `deskpi3`, `dacpi`: Gitea HA 랩 골격
3. `macmini-103`: LLM backend 온보딩
4. `yklee-n5095`: OpenClaw 임시 배치 또는 보류 결정
5. Jenkins: 별도 후보 확보 후 재검토

## Optional Alternative

구성을 더 단순하게 시작하고 싶다면 다음 단순안도 가능하다.

- `yklee-n5095`: PostgreSQL + Redis + 단일 Gitea
- `macmini-103`: primary inference backend

그 다음에 Gitea 를 `deskpi` 클러스터로 확장

이 방식은 시작은 빠르지만, 처음부터 HA 테스트를 하려는 목적에는 덜 맞다.

## Decision

현재 플릿 기준 1차 권장안:

- OpenClaw: `yklee-n5095` 임시 배치 또는 보류
- LLM backend: `macmini-103`
- PostgreSQL + Redis: `yklee-n5095`
- Gitea Community HA lab:
  - LB: `dacpi`
  - app: `deskpi1`, `deskpi2`
  - shared storage: `deskpi3`
- Jenkins controller: `deferred`
- Jenkins / Gitea runner 확장 후보: `deskpi4`~`deskpi6`, `yklee-n5095`, 추후 `macmini-103`

## OpenClaw Logical Architecture

```mermaid
flowchart LR
  O["OpenClaw Server<br/>yklee-n5095 or deferred"] --> L["LLM API<br/>macmini-103"]
  U["Users"] --> P["Reverse Proxy<br/>internal ingress"]
  P --> O
  O --> G["Gitea HA Lab<br/>dacpi + deskpi1/2/3 + yklee-n5095"]
  O --> J["Jenkins<br/>deferred"]
  G --> D["PostgreSQL + Redis<br/>yklee-n5095"]
```

핵심 해석:

- OpenClaw는 control plane
- `macmini-103` 은 model plane
- Gitea/Jenkins는 integration targets
- PostgreSQL/Redis는 Gitea 상태 계층

## References

- OpenClaw requirements: https://openclawdoc.com/docs/getting-started/requirements/
- OpenClaw installation: https://openclawdoc.com/docs/getting-started/installation/
- OpenClaw configuration: https://openclawdoc.com/en/docs/configuration/
- LM Studio local server: https://lmstudio.ai/docs/developer/core/server
- LM Studio serve on local network: https://lmstudio.ai/docs/developer/core/server/serve-on-network
- LM Studio OpenAI compatibility: https://lmstudio.ai/docs/developer/openai-compat
- Gitea overview: https://docs.gitea.com/
- Gitea config cheat sheet: https://docs.gitea.com/administration/config-cheat-sheet
- Gitea act runner: https://docs.gitea.com/usage/actions/act-runner
- Gitea Enterprise HA topology reference: https://docs.gitea.com/enterprise/installation/high-availability
- Jenkins Linux install guide: https://www.jenkins.io/doc/book/installing/linux/
- Jenkins Java support policy: https://www.jenkins.io/doc/book/platform-information/support-policy-java/
