#!/usr/bin/env bash
# 게임 스튜디오의 골격을 만든다. 이미 있는 파일은 그대로 둔다.
# 사용법: scaffold.sh <저장소 경로>
set -euo pipefail
root=${1:?사용법: scaffold.sh <저장소 경로>}
[ -d "$root" ] || { echo "폴더가 없습니다: $root" >&2; exit 1; }
cd "$root"
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || git init -q
put() { # 경로. 내용은 표준 입력
  if [ -e "$1" ]; then cat >/dev/null; echo "그대로 둠: $1"; else mkdir -p "$(dirname "$1")"; cat >"$1"; echo "만듦: $1"; fi
}
put README.md <<'T'
# Game Studio

게임과 게임 제작 기술을 함께 쌓아 가는 저장소입니다. 비상업/연구용입니다.

| 폴더 | 역할 |
|---|---|
| `asset-studio/` | 모델, 리깅, 애니메이션, 재질, 소리 생성 파이프라인 |
| `games/` | 게임. 하나가 폴더 하나이며 단독으로 실행됩니다 |
| `Showcase/` | 에셋과 게임을 한눈에 보는 전시관 |
| `Knowledge/` | 기술 조사, 노하우, 결정 기록 |

진행 계획은 [ROADMAP.md](ROADMAP.md), 폴더 사이의 규칙은 [CONVENTIONS.md](CONVENTIONS.md)에 있습니다.
T
put CONVENTIONS.md <<'T'
# 폴더 격리와 연동 규칙

1. **게임은 서로를 import하지 않습니다.** 공유할 코드는 두 번째 게임이 실제로 필요로 할 때 뺍니다.
2. **게임은 `asset-studio/`의 소스를 직접 참조하지 않습니다.** 내보낸 결과물을 게임 폴더로 복사해 씁니다.
3. **에셋마다 출처를 남깁니다.** 이름, 원본 URL, 라이선스, 수정 여부를 옆의 `ASSETS.md`에 적습니다. 불분명하면 쓰지 않습니다.
4. **`asset-studio/research-only/`에는 재배포가 제한된 자료를 둡니다.** git에 올라가지 않습니다. SMPL-X 모델 파일이 해당합니다.
5. **`Showcase/`는 읽기만 합니다.** 원본을 복제하거나 고치지 않습니다.
T
put ROADMAP.md <<'T'
# 로드맵

각 관문을 통과하지 못하면 다음으로 넘어가지 않고 고치거나 폐기합니다.

| 관문 | 만드는 것 | 상태 |
|---|---|---|
| 0. 기반 | 골격, 조사, 도구 검증 | |
| 1. 손맛 | 회색 공간에서 이동, 카메라, 핵심 동작 | |
| 2. 캐릭터 | 모델, 리그, 애니메이션 | |
| 3. 버티컬 슬라이스 | 완성 품질의 한 판 | |
| 4. 확장 | 같은 품질의 콘텐츠 추가 | |
| 5. 전시 | Showcase, 회고 | |

## 확인하지 못한 것
T
put asset-studio/README.md <<'T'
# Asset Studio

- `pipeline/` 생성, 최적화, 내보내기
- `characters/`, `rigging/`, `animation/`, `materials/`, `environments/`, `audio/`
- `research-only/` 재배포 제한 자료 (git 제외)

하위 폴더는 첫 파일이 들어갈 때 만듭니다.
T
put asset-studio/research-only/README.md <<'T'
# 재배포 제한 자료

이 README를 빼고 git에 올라가지 않습니다. SMPL-X 모델은 공식 사이트에서 본인 계정으로 약관에 동의하고 받은 파일만 둡니다.
T
put games/README.md <<'T'
# Games

| 게임 | 장르 | 상태 |
|---|---|---|
T
put Showcase/README.md <<'T'
# Showcase

에셋과 게임을 한눈에 보는 전시관입니다.
T
put Knowledge/README.md <<'T'
# Knowledge

확인한 것은 출처와 함께 적고, 추론과 확인하지 못한 것을 구분합니다.

## 결정 기록

## 플레이테스트 기록
T
# .gitignore는 덮어쓰지 않고 빠진 줄만 더한다. 제한 자료가 커밋되지 않게 하는 줄이라 빠지면 안 된다.
touch .gitignore
[ ! -s .gitignore ] || [ -z "$(tail -c1 .gitignore)" ] || echo >>.gitignore
for line in 'node_modules/' 'dist/' '.venv/' '__pycache__/' '*.blend1' '.DS_Store' 'asset-studio/research-only/*' '!asset-studio/research-only/README.md'; do
  grep -qxF -- "$line" .gitignore || { echo "$line" >>.gitignore; echo ".gitignore에 더함: $line"; }
done
