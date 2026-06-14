# Server Status Briefing

Generated at: `2026-06-14T14:33:14.516423+00:00`

## Fleet Summary

| Healthy | Pending | Warning | Critical | Drifted |
| --- | --- | --- | --- | --- |
| 10 | 0 | 0 | 1 | 0 |

## Top Findings

- macmini-103: ssh unreachable

## Host Briefs

| Host | Status | Role | Platform | Apps | Failed | Reboot | Root Disk | External SSD | Load |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dacpi | healthy | edge | Debian GNU/Linux 13 (trixie) | 0 | 0 | no | 11G / 59G (19%) | - | 2.00 1.80 1.70 |
| deskpi1 | healthy | edge | Debian GNU/Linux 13 (trixie) | 2 | 0 | no | 13G / 59G (23%) | /srv/external_ssd: 9.3G / 477G (2%) | 2.16 1.89 1.90 |
| deskpi2 | healthy | edge | Debian GNU/Linux 13 (trixie) | 2 | 0 | no | 11G / 59G (19%) | /srv/external_ssd: 9.2G / 477G (2%) | 2.79 1.78 1.71 |
| deskpi3 | healthy | edge | Debian GNU/Linux 13 (trixie) | 0 | 0 | no | 9.3G / 59G (17%) | /srv/external_ssd: 11G / 477G (3%) | 1.35 1.42 1.42 |
| deskpi4 | healthy | edge | Debian GNU/Linux 13 (trixie) | 0 | 0 | no | 9.3G / 59G (17%) | /srv/external_ssd: 9.2G / 477G (2%) | 1.43 1.50 1.49 |
| deskpi5 | healthy | edge | Debian GNU/Linux 13 (trixie) | 3 | 0 | no | 13G / 59G (24%) | /srv/external_ssd: 9.2G / 477G (2%) | 2.15 1.58 1.37 |
| deskpi6 | healthy | edge | Debian GNU/Linux 13 (trixie) | 3 | 0 | no | 11G / 59G (19%) | /srv/external_ssd: 9.2G / 477G (2%) | 1.31 1.51 1.48 |
| macmini-103 | critical | general | macOS (draft) | 0 | None | no | - | - | None |
| plex | healthy | media | Ubuntu 25.10 | 10 | 0 | no | 209G / 468G (47%) | - | 0.09 0.05 0.01 |
| yklee-6600H | healthy | general | Ubuntu 26.04 LTS | 5 | 0 | no | 68G / 468G (16%) | - | 0.01 0.01 0.00 |
| yklee-n5095 | healthy | general | Ubuntu 24.04.4 LTS | 3 | 0 | no | 14G / 233G (6%) | - | 0.01 0.08 0.11 |

## Host Notes

### dacpi

- CPU: `Cortex-A72`
- Memory: `7.6 GiB`
- Root disk: `11G / 59G used (19%, 46G free)`
- Root mountpoint: `/`
- External SSD: `none`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `0`
- Load average: `2.00 1.80 1.70`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### deskpi1

- CPU: `Cortex-A72`
- Memory: `3.7 GiB`
- Root disk: `13G / 59G used (23%, 44G free)`
- Root mountpoint: `/`
- External SSD: `/srv/external_ssd 9.3G / 477G used (2%, 468G free)`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `2`
- Load average: `2.16 1.89 1.90`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### deskpi2

- CPU: `Cortex-A72`
- Memory: `3.7 GiB`
- Root disk: `11G / 59G used (19%, 46G free)`
- Root mountpoint: `/`
- External SSD: `/srv/external_ssd 9.2G / 477G used (2%, 468G free)`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `2`
- Load average: `2.79 1.78 1.71`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### deskpi3

- CPU: `Cortex-A72`
- Memory: `3.7 GiB`
- Root disk: `9.3G / 59G used (17%, 47G free)`
- Root mountpoint: `/`
- External SSD: `/srv/external_ssd 11G / 477G used (3%, 467G free)`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `0`
- Load average: `1.35 1.42 1.42`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### deskpi4

- CPU: `Cortex-A72`
- Memory: `3.7 GiB`
- Root disk: `9.3G / 59G used (17%, 47G free)`
- Root mountpoint: `/`
- External SSD: `/srv/external_ssd 9.2G / 477G used (2%, 468G free)`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `0`
- Load average: `1.43 1.50 1.49`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### deskpi5

- CPU: `Cortex-A72`
- Memory: `3.7 GiB`
- Root disk: `13G / 59G used (24%, 43G free)`
- Root mountpoint: `/`
- External SSD: `/srv/external_ssd 9.2G / 477G used (2%, 468G free)`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `3`
- Load average: `2.15 1.58 1.37`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### deskpi6

- CPU: `Cortex-A72`
- Memory: `3.7 GiB`
- Root disk: `11G / 59G used (19%, 46G free)`
- Root mountpoint: `/`
- External SSD: `/srv/external_ssd 9.2G / 477G used (2%, 468G free)`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `3`
- Load average: `1.31 1.51 1.48`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### macmini-103

- CPU: `None`
- Memory: `None GiB`
- Root disk: `None / None used (None, None free)`
- Root mountpoint: `None`
- External SSD: `none`
- Reachable: `False`
- Failed services: `None`
- Reboot required: `None`
- Applications: `0`
- Load average: `None`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `ssh unreachable`

### plex

- CPU: `13th Gen Intel(R) Core(TM) i5-1335U`
- Memory: `14.9 GiB`
- Root disk: `209G / 468G used (47%, 236G free)`
- Root mountpoint: `/`
- External SSD: `none`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `10`
- Load average: `0.09 0.05 0.01`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### yklee-6600H

- CPU: `AMD Ryzen 5 6600H with Radeon Graphics`
- Memory: `11.0 GiB`
- Root disk: `68G / 468G used (16%, 377G free)`
- Root mountpoint: `/`
- External SSD: `none`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `5`
- Load average: `0.01 0.01 0.00`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

### yklee-n5095

- CPU: `Intel(R) Celeron(R) N5095 @ 2.00GHz`
- Memory: `7.6 GiB`
- Root disk: `14G / 233G used (6%, 208G free)`
- Root mountpoint: `/`
- External SSD: `none`
- Reachable: `True`
- Failed services: `0`
- Reboot required: `False`
- Applications: `3`
- Load average: `0.01 0.08 0.11`
- Last probe: `2026-06-14T14:33:14.424556+00:00`
- Findings: `none`

