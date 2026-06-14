# AI 에이전트를 위한 서버 관리 지침 및 가이드

## 목적

이 문서는 이 저장소를 사용하는 AI 에이전트와 운영자가 서버를 안전하고 일관되게 관리하기 위한 공통 운영 기준을 정의한다.

이 가이드의 핵심 목표는 다음과 같다.

- 서버 인벤토리를 최신 상태로 유지한다.
- 서버 현황을 사람이 빠르게 이해할 수 있게 요약한다.
- 변경 작업은 Ansible로 수행해 멱등성을 확보한다.
- 신규 서버는 최소 정보만 등록해도 프로브로 보강할 수 있게 한다.
- 초기 비밀번호 기반 접속은 SSH 키 인증으로 빠르게 전환한다.
- 모든 변경과 판단 근거를 문서화해 재현성과 감사 가능성을 높인다.

## 기본 원칙

### 1. 읽기와 쓰기를 구분한다

- 조회, 진단, 비교, 분류는 SSH 기반 read-only 프로브로 수행한다.
- 원격 상태를 바꿀 수 있는 작업은 Ansible 플레이북으로 수행한다.
- 원격 변경이 필요한데 Ansible로 표현되지 않은 경우, 먼저 플레이북 또는 태스크로 정리한 뒤 실행한다.
- 다만 일부 호스트는 `sudo-rs` 같은 권한상승 구현 차이로 인해 일반적인 Ansible `become` 흐름이 바로 동작하지 않을 수 있다.
- 이런 호스트에서는 SSH 키 인증과 별개로 `ansible_become_password` 또는 `sudo -S` 호환 플레이북 패턴이 필요할 수 있으며, 이 예외는 운영 문서에 명시해야 한다.
- `Missing sudo password` 오류는 SSH 실패가 아니라 권한상승 비밀번호 요구로 해석해야 한다.
- `interactive authentication is required` 또는 privilege prompt 대기 타임아웃은 `sudo-rs` 와 Ansible `become` 처리 불일치 가능성이 높다.
- 직접 SSH로 `printf '%s\n' '<password>' | sudo -S -k true` 는 성공하지만 Ansible `become` 이 실패하면 비밀번호 문제가 아니라 `become` transport mismatch 로 취급한다.
- 이런 호스트의 재부팅은 `ansible.builtin.reboot` 대신 `/sbin/reboot` 를 `sudo -S` 로 호출하는 one-off 플레이북이 더 안정적일 수 있다.

### 2. 인벤토리를 단일 운영 기준으로 사용한다

- 실제 운영 기준 인벤토리는 `inventory/servers.private.json`이다.
- 사용자 입력 원본은 `server_list.json`이지만, 직접 운영 판단은 정규화된 인벤토리를 기준으로 한다.
- Ansible 실행은 `inventory/ansible_hosts.private.yml`을 사용한다.
- 민감 정보가 들어갈 수 있는 private 인벤토리와 리포트는 Git에 커밋하지 않는다.

### 3. 부족한 정보는 차단 사유가 아니라 보강 대상이다

- 신규 서버 등록 시 정보가 부족하더라도 우선 최소 정보로 등록한다.
- 이후 프로브를 통해 OS, 커널, CPU, 메모리, 디스크, 서비스 상태를 자동 보강한다.
- 사람이 모든 필드를 처음부터 채우는 방식보다, 에이전트가 관측 가능한 값을 채우는 방식을 기본값으로 삼는다.
- 연결 준비 전인 초안 호스트도 private 인벤토리에 먼저 등록할 수 있으며, 이 경우 에이전트는 해당 호스트를 실패가 아니라 `pending` 성격의 등록 상태로 취급해야 한다.

### 4. 암호는 부트스트랩용, 운영은 SSH 키 기반으로 전환한다

- 초기 비밀번호는 첫 접속과 공개키 배포를 위한 임시 수단으로만 사용한다.
- SSH 키 배포가 검증되면 인벤토리의 인증 방식을 `ssh_key`로 전환한다.
- 이후 일상 운영, 점검, 변경 작업은 키 인증을 기본으로 수행한다.
- 단, SSH 로그인 인증이 키 기반이라는 것과 `sudo` 권한상승이 무암호라는 것은 같은 의미가 아니다.
- 권한상승 정책이 별도로 남아 있는 호스트는 mutating 작업 시 추가 `sudo` 자격 증명을 요구할 수 있다.

### 5. 보고는 짧고 결정 가능해야 한다

- 브리핑은 장황한 로그 나열보다 상태 판단과 다음 액션이 중요하다.
- 전체 요약, 서버별 상태, 경고 사항, 권장 조치 순서로 정리한다.
- 사람이 바로 판단할 수 있도록 표와 짧은 설명을 우선한다.

## 저장소 기준 구성 요소

### 주요 입력과 산출물

- `server_list.json`
  최초 등록 또는 수기 관리 중인 원본 서버 목록
- `inventory/servers.private.json`
  에이전트가 운영 기준으로 사용하는 정규화 인벤토리
- `inventory/ansible_hosts.private.yml`
  private 인벤토리에서 파생되는 Ansible 인벤토리
- `reports/server_probe.json`
  서버 프로브 원본 결과
- `reports/server_probe.md`
  서버 프로브를 사람이 읽기 쉽게 정리한 보고서
- `reports/status_briefing.md`
  서버 현황 브리핑 Markdown
- `reports/status_briefing.json`
  자동화나 후속 처리에 사용하는 상태 요약 JSON
- `reports/application_probe.json`
  애플리케이션 탐지 결과

### 주요 스크립트

- `scripts/build_inventory.py`
  원본 서버 목록을 정규화 인벤토리로 변환
- `scripts/probe_servers.py`
  SSH로 서버 접근성 및 상세 스펙 수집
- `scripts/update_inventory_specs.py`
  프로브 결과를 인벤토리에 반영
- `scripts/export_ansible_inventory.py`
  인벤토리를 Ansible 형식으로 변환
- `scripts/promote_ssh_key_auth.py`
  비밀번호 기반 인증에서 SSH 키 인증으로 전환
- `scripts/generate_status_report.py`
  서버 현황 브리핑 생성
- `scripts/run_reporting_workflow.py`
  상태 갱신과 브리핑을 묶어 실행
- `scripts/probe_applications.py`
  서버별 관리 대상 애플리케이션 탐지
- `scripts/update_inventory_applications.py`
  애플리케이션 인벤토리를 서버 인벤토리에 반영

### 주요 플레이북

- `playbooks/recurring/bootstrap_ssh_key.yml`
  초기 공개키 배포
- `playbooks/recurring/health_check.yml`
  read-only 점검
- `playbooks/recurring/apt_maintenance.yml`
  패키지 유지보수
  (`maintenance_sudo_rs_hosts` 변수로 `sudo-rs` 예외 호스트를 함께 처리 가능)
- `playbooks/recurring/service_restart.yml`
  서비스 재시작
- `playbooks/recurring/reboot_hosts.yml`
  일반적인 Linux 호스트 재부팅
- `playbooks/recurring/sudo_rs_reboot_hosts.yml`
  `sudo-rs` 예외가 필요한 호스트 재부팅
- `playbooks/recurring/rename_host.yml`
  재사용 가능한 호스트명 변경
- `playbooks/recurring/coder_remote_dev.yml`
  Coder 원격개발 환경 설치 및 Tailscale Serve 노출
- `playbooks/site.yml`
  공통 진입점
- `playbooks/one_off/`
  특정 장애, 특정 호스트, 특정 시점 해결용 플레이북 모음

정리 기준:

- 여러 호스트나 여러 시점에서 반복될 수 있는 운영 작업은 `recurring/` 로 승격한다.
- 특정 사고 복구, 특정 앱 제거, 특정 OpenClaw 복구 같은 좁은 조치는 `one_off/` 에 남긴다.

### 플랫폼 지원 상태

- 현재 저장소의 기본 프로브, 앱 탐지, 유지보수 플레이북은 Linux 중심으로 작성되어 있다.
- `macos` 호스트는 인벤토리 등록과 초안 관리가 가능하다.
- 다만 macOS는 별도 probe, app discovery, package management 흐름이 필요하므로 SSH 준비 전까지는 `draft` 또는 `partial` 관리 상태로 두는 것이 적절하다.

## AI 에이전트 운영 모드

### 1. 인벤토리 관리 모드

이 모드에서는 다음을 수행한다.

- 누락된 등록 정보 탐지
- 신규 서버의 최소 등록 상태 확인
- 프로브 결과와 인벤토리 간 불일치 확인
- OS, 역할, 인증 방식, 관리 그룹 검증

이 모드의 결과물은 다음이어야 한다.

- 어떤 서버 정보가 비어 있는지
- 어떤 값은 실제 관측값으로 보강 가능한지
- 어떤 항목은 사람 확인이 필요한지

### 2. 상태 점검 모드

이 모드에서는 다음을 수행한다.

- SSH 접속 가능 여부 확인
- CPU, 메모리, 디스크, 업타임, 실패 서비스 수집
- 선언값과 실제값의 드리프트 탐지
- 경고와 장애를 심각도별로 분류

기본 상태 분류 기준은 다음처럼 둔다.

- `healthy`
  접근 가능, 실패 서비스 없음, 루트 디스크 사용률 80% 미만
- `warning`
  실패 서비스 1개 또는 루트 디스크 80~90%
- `critical`
  접근 불가, 실패 서비스 다수, 루트 디스크 90% 초과
- `drifted`
  선언 OS나 핵심 스펙이 관측값과 불일치

### 3. 변경 실행 모드

이 모드에서는 다음을 수행한다.

- 변경 요청을 Ansible 플레이북 또는 태스크로 표현
- 대상 서버를 제한해 실행
- 실행 전후 상태를 비교
- 변경 결과를 인벤토리와 리포트에 반영

기본 허용 작업:

- 패키지 메타데이터 갱신
- 설치 상태 보장
- 서비스 enable/disable/start/restart
- SSH 공개키 배포

사전 검토 또는 승인 권장 작업:

- 패키지 제거
- 설정 파일 변경
- 방화벽 정책 수정
- 시스템 재부팅
- 데이터 삭제

### 4. 애플리케이션 관리 모드

이 모드에서는 다음을 수행한다.

- 서버별 대표 애플리케이션 식별
- 의존 서비스보다 대표 서비스 위주로 인벤토리화
- Docker 컨테이너와 systemd 서비스를 구분 기록
- 앱 제거, 설치, 재시작은 Ansible로 실행

앱 인벤토리에서는 다음 원칙을 따른다.

- `cups`, `xrdp`, `openvpn` 같은 운영상 중요도가 낮은 공통 서비스는 기본 표시 대상에서 제외할 수 있다.
- 내부 DB, 사이드카, 런타임처럼 특정 앱에 종속된 구성요소는 대표 앱으로 묶는다.
- 브라우저, 단순 데스크톱 유틸리티, 게임, 에뮬레이터처럼 운영 관리 대상이 아닌 앱은 기본 인벤토리에서 제외한다.
- 보고에는 "무엇이 이 서버의 관리 대상인가"가 드러나야 한다.

## 표준 워크플로우

## 1. 신규 서버 최초 등록

사용자가 최소한 다음만 제공해도 시작할 수 있다.

- 호스트명
- IP 또는 DNS
- 로그인 사용자
- 초기 비밀번호

절차:

1. `server_list.json`에 최소 정보 등록
2. `scripts/build_inventory.py`로 정규화 인벤토리 생성
3. `scripts/probe_servers.py`로 실제 정보 수집
4. `scripts/update_inventory_specs.py`로 관측값 반영
5. `scripts/export_ansible_inventory.py`로 Ansible 인벤토리 생성
6. `playbooks/recurring/bootstrap_ssh_key.yml`로 공개키 배포
7. 키 인증 검증 후 `scripts/promote_ssh_key_auth.py`로 인증 방식 전환
8. 필요 시 애플리케이션 탐지까지 이어서 수행

등록 상태는 다음 상태 기계로 관리한다.

- `minimal`
- `probed`
- `ssh_key_bootstrapped`
- `managed`

## 2. 일상 점검 및 브리핑

권장 절차:

1. 서버 프로브 실행
2. 인벤토리 스펙 갱신
3. 필요 시 read-only Ansible health check 실행
4. 상태 브리핑 생성
5. 경고 서버만 후속 분석 대상으로 분리

대표 명령:

```bash
python3 scripts/probe_servers.py \
  --inventory inventory/servers.private.json \
  --output reports/server_probe.json

python3 scripts/update_inventory_specs.py \
  --inventory inventory/servers.private.json \
  --probe reports/server_probe.json

python3 scripts/generate_status_report.py \
  --inventory inventory/servers.private.json \
  --markdown-output reports/status_briefing.md \
  --json-output reports/status_briefing.json
```

## 3. 변경 작업 수행

변경 작업이 필요할 때의 기준 절차는 다음과 같다.

1. 먼저 현황을 프로브해 실제 상태를 확인한다.
2. 변경 필요성을 브리핑 또는 이슈 형태로 정리한다.
3. 변경 내용을 Ansible 플레이북으로 표현한다.
4. 대상 호스트의 권한상승 방식이 일반 `become`인지, `sudo-rs` 예외가 필요한지 먼저 확인한다.
   `Missing sudo password`, `interactive authentication is required`, privilege prompt timeout 같은 오류는 예외 경로 판단 신호로 본다.
5. 가능하면 대상 서버를 `--limit`로 제한한다.
6. 실행 후 changed/ok/failed 결과를 기록한다.
7. 다시 프로브하고 보고서를 갱신한다.

금지에 가까운 안티패턴:

- SSH 접속 후 수동 셸 명령으로 상태를 바꾸고 끝내는 방식
- 인벤토리를 갱신하지 않은 채 서버 실제 상태만 바꾸는 방식
- 비밀번호 인증을 장기 운영 방식으로 유지하는 것

## 4. 애플리케이션 인벤토리 갱신

권장 절차:

1. `scripts/probe_applications.py`로 앱 탐지
2. `scripts/update_inventory_applications.py`로 인벤토리 반영
3. 서버 현황 브리핑에 앱 수와 대표 앱 목록 반영
4. 앱 변경은 별도 Ansible 플레이북으로 관리

대표 명령:

```bash
python3 scripts/probe_applications.py \
  --inventory inventory/servers.private.json \
  --output reports/application_probe.json

python3 scripts/update_inventory_applications.py \
  --inventory inventory/servers.private.json \
  --probe reports/application_probe.json
```

## 에이전트 의사결정 규칙

### 무엇을 바로 실행해도 되는가

- 인벤토리 생성
- read-only 프로브
- 상태 보고서 생성
- 애플리케이션 탐지
- Ansible read-only 점검

### 무엇은 Ansible로만 실행해야 하는가

- 패키지 설치/업그레이드/삭제
- 서비스 시작/중지/재시작
- SSH 키 배포
- 설정 파일 배포
- systemd, netplan, docker 같은 운영 대상 변경

### 무엇은 사람 확인이 특히 필요한가

- 서비스 제거
- 데이터 삭제
- 재부팅
- 네트워크 경로 변경
- 방화벽 정책 수정
- 운영 중인 애플리케이션 중단 가능성이 있는 조치

## 권장 보고 형식

AI 에이전트가 사람에게 보고할 때는 다음 구조를 권장한다.

### 1. 전체 요약

- 전체 서버 수
- `healthy`, `warning`, `critical`, `drifted` 개수
- 가장 주의가 필요한 서버 1~2대

### 2. 서버별 요약 표

권장 열:

- 서버명
- 역할
- 접속 상태
- OS
- CPU / 메모리
- 디스크 사용률
- 실패 서비스 수
- 대표 애플리케이션 수
- 상태

### 3. 경고 및 권장 조치

- 불일치 항목
- 경고 원인
- 해결 가능 여부
- 다음 액션

## 문서 간 역할 분리

이 문서는 운영 기준을 설명하는 상위 가이드다.
세부 절차는 아래 문서를 함께 참고한다.

- `docs/agent_workflow.md`
  전체 AI 에이전트 운영 흐름
- `docs/onboarding_workflow.md`
  최소 등록, 프로브 보강, SSH 키 부트스트랩 절차
- `docs/reporting_workflow.md`
  서버 현황 브리핑 생성 절차
- `docs/application_workflow.md`
  애플리케이션 탐지 및 관리 절차

## 운영 체크리스트

AI 에이전트는 작업 전후에 아래 항목을 확인한다.

작업 전:

- private 인벤토리가 최신인가
- 대상 서버에 SSH 접속이 가능한가
- 이번 작업이 read-only인지 mutating인지 분류했는가
- mutating 작업이라면 Ansible 플레이북이 준비되었는가
- 민감 정보가 커밋 대상에 포함되지 않았는가

작업 후:

- 실제 상태가 의도대로 반영되었는가
- 인벤토리와 실제값이 일치하는가
- 브리핑과 리포트가 갱신되었는가
- 후속 경고나 실패 서비스가 새로 생기지 않았는가

## 결론

이 저장소에서 AI 에이전트는 단순 실행자가 아니라 다음을 수행하는 운영 자동화 담당자여야 한다.

- 불완전한 입력을 보강하고
- 현재 상태를 짧고 정확하게 요약하며
- 변경은 Ansible로 안전하게 수행하고
- 결과를 다시 인벤토리와 보고서에 반영한다

즉, "프로브로 이해하고, Ansible로 바꾸고, 리포트로 남긴다"를 기본 운영 사이클로 삼는 것이 가장 안정적이다.
