#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
echo 'Reel3D'
echo '편집기에서 내보낸 JSON을 이 창에 끌어다 놓은 뒤 Enter를 누르세요.'
echo '기본 에피소드는 bell, cups, star, day 중 하나를 입력하세요.'
read -r 'answer?대본 › '
if [[ -z "$answer" ]]; then exit 0; fi
story=${(Q)answer}
quality=$(python3 -B - "$story" <<'PY'
import sys
from studio.pipeline import read_story
try:
    data=read_story(sys.argv[1])
    print('story' if data.get('style','neon')=='neon' else 'final')
except (OSError, ValueError) as exc:
    sys.exit(f'대본을 읽을 수 없습니다. {exc}')
PY
)
python3 -B shorts.py render "$story" --quality "$quality"
echo '제작 완료. 이 폴더 안의 build에서 확인하세요.'
