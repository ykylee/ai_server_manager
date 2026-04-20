# Home Lab Bootstrap Workflow

## Goal

이 문서는 현재 저장소의 홈랩 구성안을 실제 배포 단위로 시작하기 위한 실행 순서를 정리한다.

현재 기준 1차 목표는 다음이다.

- `yklee-n5095`: PostgreSQL + Redis
- `deskpi3`: Gitea shared storage NFS export
- `dacpi`: Gitea ingress HAProxy
- `deskpi1`, `deskpi2`: Gitea app nodes
- `macmini-103`: 추후 OpenClaw용 LLM backend
- Jenkins, OpenClaw control plane: 후속 단계

## Phase 1. Prepare Stack Variables

비밀값과 네트워크 세부값은 Git에 올리지 않는 별도 파일로 관리한다.

1. [inventory/lab_stack.example.yml](/Users/yklee/repos/server_manager/inventory/lab_stack.example.yml)을 복사해 `inventory/lab_stack.private.yml` 생성
2. 다음 값을 실제 환경에 맞게 채움

- PostgreSQL 접속 정보
- Redis 비밀번호
- Gitea secret key / internal token
- Gitea backend IP
- NFS export 대상 대역

## Phase 2. Build Or Refresh Private Inventory

```bash
python3 scripts/build_inventory.py \
  --input server_list.json \
  --output inventory/servers.private.json

python3 scripts/export_ansible_inventory.py \
  --inventory inventory/servers.private.json \
  --output inventory/ansible_hosts.private.yml
```

## Phase 3. Apply Foundation Layer

Foundation 계층은 반복 실행 가능한 플레이북으로 분리되어 있다.

```bash
ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/homelab_foundation.yml \
  -e @inventory/lab_stack.private.yml
```

개별 적용도 가능하다.

```bash
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/postgresql_single_node.yml -e @inventory/lab_stack.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/redis_single_node.yml -e @inventory/lab_stack.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/nfs_server.yml -e @inventory/lab_stack.private.yml
ansible-playbook -i inventory/ansible_hosts.private.yml playbooks/recurring/haproxy_gitea.yml -e @inventory/lab_stack.private.yml
```

## Phase 4. Apply Gitea App Nodes

```bash
ansible-playbook \
  -i inventory/ansible_hosts.private.yml \
  playbooks/recurring/homelab_gitea_lab.yml \
  -e @inventory/lab_stack.private.yml
```

이 단계는 `deskpi1`, `deskpi2` 에 동일한 애플리케이션 노드 구성을 적용한다.

## Phase 5. Verify And Refresh Reports

배포 후에는 반드시 상태와 앱 인벤토리를 다시 수집한다.

```bash
python3 scripts/probe_servers.py \
  --inventory inventory/servers.private.json \
  --output reports/server_probe.json

python3 scripts/update_inventory_specs.py \
  --inventory inventory/servers.private.json \
  --probe reports/server_probe.json

python3 scripts/probe_applications.py \
  --inventory inventory/servers.private.json \
  --output reports/application_probe.json

python3 scripts/update_inventory_applications.py \
  --inventory inventory/servers.private.json \
  --probe reports/application_probe.json

python3 scripts/generate_status_report.py \
  --inventory inventory/servers.private.json \
  --markdown-output reports/status_briefing.md \
  --json-output reports/status_briefing.json
```

## Current Deployment Status

`2026-04-18 12:38` 기준 Phase 1 완료:
- ✅ PostgreSQL 16 설치됨 (yklee-n5095)
- ✅ Redis 설치됨 (yklee-n5095)
- ⏳ Phase 2 준비됨 (NFS, HAProxy, Gitea)

## Current Scope Boundary

이번 워크플로우는 우선 Gitea 랩의 기반 계층과 앱 노드까지를 대상으로 한다.

아직 후속 단계로 남겨둔 항목:

- `macmini-103` 의 LM Studio API 검증
- OpenClaw control plane 배치
- Jenkins controller / agent 구성
- Gitea runner 추가
- PostgreSQL 백업 및 failover 실험

## Notes

- 모든 상태 변경은 Ansible로 적용한다.
- 실제 적용 전에는 대상 호스트의 SSH 키 접속과 sudo 정책을 다시 확인한다.
- `sudo-rs` 호스트가 개입되는 경우 기존 저장소 예외 패턴을 우선 따른다.
- Foundation을 먼저 올리고, 검증 후 Gitea app nodes를 올리는 순서가 기본이다.

