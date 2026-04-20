# OpenClaw + Gitea Lab Proposal

## Goal

이 문서는 현재 홈랩 서버 구성을 기준으로 다음 실험 환경의 1차 배치안을 정리한다.

- OpenClaw 원격 인터페이스
- Gitea Community 기반 HA 유사 구성 테스트
- PostgreSQL 백엔드
- Jenkins 기반 CI 테스트

이 문서는 "지금 있는 서버로 무엇을 어디에 우선 배치할지"를 빠르게 결정하기 위한 초안이다.

## Latest Review Summary

`2026-04-18` 기준 최신 검토 결과는 다음과 같다.

- `bazzite`: OS 재설치 후 healthy 상태, 이번 배치안에서 제외 (게aming 목적)
- `plex`: healthy로 복귀, 미디어 역할 유지 (131일 → 재부팅 완료)
- `yklee-n5095`: healthy로 복귀, PostgreSQL/Redis 설치 준비됨 (5일 → 재부팅 완료)
- deskpi 클러스터: 모두 healthy, Gitea HA Lab 준비 완료
- macmini-103: 여전히 pending/unreachable, SSH 온보딩 필요
- **아무것도 배포되지 않음** - 구성안만 문서화된 상태

### Current Deployment Status

| 컴포넌트 | 상태 | Notes |
|----------|------|-------|
| PostgreSQL | ✅ 설치됨 | yklee-n5095 (2026-04-18) |
| Redis | ✅ 설치됨 | yklee-n5095 (2026-04-18) |
| MooseFS Master | ✅ 설치됨 | deskpi3 (2026-04-18) |
| MooseFS ChunkServer | ✅ 설치됨 | deskpi1~6 (6개, 2.7TB) |
| NFS (deskpi3) | 미설치 | alternatives |
| HAProxy (dacpi) | 미설치 | Phase 2 준비됨 |
| Gitea (deskpi1/2) | 미설치 | Phase 2 준비됨 |
| LLM Backend | 미설치 | 온보딩 필요 |
| OpenClaw | 미설치 | 보류 |

### Storage Options Analysis

| 솔루션 | RAM | ARM | 권�도 | Notes |
|--------|-----|-----|--------|-------|
| GlusterFS | 4GB+ | ⚠️ crash | ❌ | Pi 4에서 memory 부족 + crash |
| **MooseFS** | 256MB+ | ✅ | ❌ | 속도 문제 (~10MB/s, Gitea에 부적합) |
| **NFS** | 50MB | ✅ | ⭐⭐⭐ 권장 | 단순, 빠름 + 수동 failover 가능 |

### NFS + Failover Plan (Phase 2 - Selected)

**기본 구성**:
- Primary NFS Server: deskpi3 (192.168.0.42)
- NFS Clients: deskpi1, deskpi2 (Gitea nodes)
- Standby: deskpi2 (수동 failover용)

**고장 대응안**:

| 시나리오 | 대응 | 복구 시간 |
|----------|------|-----------|
| deskpi3 NFS 장애 | deskpi2에서 NFS 시작 | ~5 min (수동) |
| Network 단절 | client mount retry | automatic |
| Disk 장애 |RAID 미사용시 데이터 손실 | backup 필수 |

**Failover 절차**:
1. deskpi3 서비스 확인 ( `./probe_servers.py` 또는 `systemctl status nfs-kernel-server` )
2. deskpi3 접근 불가 확인
3. deskpi2에서 NFS server 시작: `systemctl start nfs-kernel-server`
4. deskpi1/2에서 mount 다시 연결

**현재 상태**: MooseFS experiment 진행중 (~10MB/s → 느림), NFS로 회귀 권장

### MooseFS Experiment Plan (Phase 2)

**架构**:
- Master: deskpi3 (192.168.0.42) ✅ 설치됨
- ChunkServers: deskpi1~2 (experiment 중)
- Metalogger: deskpi1
- Clients: deskpi1, 2 (Gitea nodes)

**현재 상태**:
- MooseFS Master: ✅ active (deskpi3)
- MooseFS ChunkServer: ✅ active (deskpi1, deskpi2)
- Storage: 954GB (2-way 복제)

** playbook 작성됨**:
- moosefs_master.yml ✅
- moosefs_chunkserver.yml ✅
- moosefs_metalogger.yml ✅
- moosefs_client.yml ✅

**해결된 Issue**: hostname resolution 문제 - `/etc/hosts`에 `mfsmaster` 추가 후 해결

### Phase 1 Deployment Log

- `2026-04-18 12:35` - PostgreSQL 16 installed on yklee-n5095
- `2026-04-18 12:38` - Redis installed on yklee-n5095
- Listening ports: PostgreSQL 5432, Redis 6379 (0.0.0.0)
- Allowed subnet: 192.168.0.0/24

### After Reboot Status Change

`2026-04-18` 재부팅 후 fleet 상태:

- `plex`: uptime 6 min (재부팅 완료)
- `yklee-n5095`: uptime 10 min (재부팅 완료)
- `macmini-103`: 여전히 unreachable (pending)

## Current Fleet Snapshot

`2026-04-18 12:22 UTC` 기준 플릿 상태:

| Host | IP | Role | Platform | CPU | RAM | Disk | Status | Uptime | Note |
|------|-----|------|----------|-----|-----|------|--------|-------|-------|------|
| dacpi | 192.168.0.86 | edge | Debian 13 | 4-core A72 | 7.6 GiB | 59G (16%) | healthy | 7 days | **MooseFS Master** |
| deskpi1 | 192.168.0.46 | edge | Debian 13 | 4-core A72 | 3.7 GiB | 59G + 477G SSD | healthy | 4 days | ChunkServer |
| deskpi2 | 192.168.0.43 | edge | Debian 13 | 4-core A72 | 3.7 GiB | 59G + 477G SSD | healthy | 4 days | ChunkServer |
| deskpi3 | 192.168.0.42 | edge | Debian 13 | 4-core A72 | 3.7 GiB | 59G + 477G SSD | healthy | 4 days | ChunkServer |
| deskpi4 | 192.168.0.41 | edge | Debian 13 | 4-core A72 | 3.7 GiB | 59G + 477G SSD | healthy | 4 days | ChunkServer |
| deskpi5 | 192.168.0.45 | edge | Debian 13 | 4-core A72 | 3.7 GiB | 59G + 477G SSD | healthy | 4 days | ChunkServer |
| deskpi6 | 192.168.0.44 | edge | Debian 13 | 4-core A72 | 3.7 GiB | 59G + 477G SSD | healthy | 4 days | ChunkServer |
| plex | 192.168.0.121 | media | Ubuntu 25.10 | 12-core i5 | 14.9 GiB | 468G | healthy | 6 min |
| yklee-n5095 | 192.168.0.38 | general | Ubuntu 24.04 | 4-core N5095 | 7.6 GiB | 233G | healthy | 10 min |
| bazzite | 192.168.0.122 | lab | Bazzite | 12-core Ryzen5 | 11.4 GiB | 475G | healthy | 21 hours |
| macmini-103 | 192.168.0.101 | general | macOS (draft) | - | - | - | pending | - |

### Current Applications Running

| Host | Applications |
|------|-------------|
| plex | Docker, Plex, code-server, Tailscale |
| yklee-n5095 | Tailscale |
| bazzite | (flatpak apps - gaming) |
| deskpi1~6, dacpi | none |
| macmini-103 | unreachable |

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

## Last Updated

- `2026-04-18 13:55`: MooseFS 속도 측정 (~10MB/s) → NFS 권장, failover plan 문서화
- `2026-04-18 13:40`: MooseFS Master dacpi로 migration 완료, deskpi3→ChunkServer
- `2026-04-18 13:27`: MooseFS 6개 ChunkServer 확장 완료 (deskpi1~6)
- `2026-04-18 13:10`: MooseFS Experiment - Master 설치됨, ChunkServer 연결 문제
- `2026-04-18 12:45`: Phase 2 - MooseFS Experiment 계획 추가 (Storage 분석)
- `2026-04-18 12:38`: Phase 1 완료 - PostgreSQL + Redis 설치됨
- `2026-04-18`: 플릿 상태 업데이트 (plex, yklee-n5095 재부팅 완료), deployment status 추가
- `2026-04-15`: 최초 구성안 작성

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
