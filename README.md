# Reel3D

Code-driven portrait animation with Blender, Python and FFmpeg. Compose a 9:16 short from JSON, preview cuts in a local editor, and export an MP4 with Korean captions, synthesized sound and an SRT file.

![Reel3D demos](docs/scenes.jpg)

Reel3D는 JSON 대본에서 카메라, 표정, 소품의 움직임과 소리를 함께 제어하는 세로 애니메이션 제작 도구입니다. 네온 거리와 낮의 주방을 코드로 구성합니다. 현재 한글 자막 합성은 macOS용입니다.

## Quick start

Clone or download the whole repository. Open **편집기.html** locally to preview three scenes and edit captions. To export a captioned demo, use Python 3, Swift with AppKit, FFmpeg and ffprobe on macOS. Rebuilding the 3D frames requires Blender 5.2 with Cycles. No API key or pip install is needed.

```sh
git clone https://github.com/TrueShine/reel3d.git
cd reel3d
python3 shorts.py render bell --quality story
```

The built-in demos use the cached 540×960 previews at 12 fps. For 24 fps output, run `python3 shorts.py render bell --quality final`. The `build/` directory receives the video, captions and title/description. Existing outputs with the same name are replaced.

## 처음 5분

1. 저장소를 내려받아 압축을 풀고 [편집기.html](편집기.html)을 Safari 또는 Chrome으로 연다. 같은 폴더의 `previews` 영상을 읽는다.
2. 샘플을 고르고 자막을 클릭한 뒤 문구, 시간, 강조, 위치를 수정한다. **JSON 내보내기**로 대본을 저장한다.
3. Mac에서 `영상 만들기.command`를 열어 JSON을 터미널에 끌어다 놓고 Enter를 누른다. 또는 아래 명령을 사용한다.
4. `build` 폴더에서 MP4, SRT와 설명용 TXT를 확인한다. 같은 이름으로 다시 실행하면 기존 세 파일을 교체한다.

```sh
python3 shorts.py check bell
python3 shorts.py render "$HOME/Downloads/bell-edit.json" --quality story
python3 shorts.py render cups --quality story
python3 shorts.py render star --quality story
```

| 샘플 | 장면 | 길이 | 빠른 편집 |
| --- | --- | ---: | --- |
| [bell](stories/bell.json) | 앞발이 벨을 누르는 순간에 소리를 맞춘다 | 3초 | story |
| [cups](stories/cups.json) | 세 컵이 호를 그리며 자리를 바꾼다 | 4초 | story |
| [star](stories/star.json) | 별이 뛰어오르면 하트가 생긴다 | 3초 | story |
| [day](stories/day.json) | 밝은 주방의 줄무늬 고양이 | 3초 | 새 렌더 |

제목, 자막, 효과음만 바꾸면 `--quality story`에서 동봉한 무자막 영상을 재사용한다. 카메라, 색상, 동작, 길이, 품질 또는 해당 장면 코드가 달라지면 Blender가 새로 렌더링한다. HTML 편집기는 영상 미리보기와 자막 편집에 쓰며 3D 애니메이션을 바꾸려면 JSON을 수정한다.

## 화질과 소리

| `--quality` | 3D 원본 | 출력 | 초당 프레임 · 픽셀당 샘플 |
| --- | --- | --- | --- |
| draft | 360×640 | 360×640 | 12 · 3 |
| story | 540×960 | 540×960 | 12 · 4 |
| final | 720×1280 | 1080×1920 | 24 · 6 |
| master | 1080×1920 | 1080×1920 | 24 · 20 |

`final`은 영상을 확대하고 1080 폭에 한글을 합성한다. 미세한 반사와 깔끔한 곡선이 중요한 최종본에는 `master`를 쓴다. 이 설정은 모든 프레임을 새로 렌더링하므로 오래 걸릴 수 있다. 60초를 24fps로 만들면 1,440장이다. 마지막으로 완료한 PNG는 캐시에 남아 같은 명령으로 이어서 만들 수 있다.

```sh
python3 shorts.py still bell --at 1.1 --out bell-detail.png
python3 shorts.py render star --quality master
python3 shorts.py render bell --no-brand --no-captions --out clean.mp4
python3 shorts.py render cups --no-music --voice narration.wav --out voice.mp4
```

- H.264, AAC 스테레오 48kHz, 9대16 세로 영상이다. `--no-captions`를 써도 SRT가 저장된다. 자막이 영상 안에 있으면 별도 자막을 함께 켤 때 글씨가 두 번 보일 수 있다.
- 배경음악, 빗소리, 벨, 물방울 등은 [sound.py](studio/sound.py)에서 합성한다. 기본본에는 사람 목소리가 없다. `--voice`는 0초부터 녹음을 더하고 배경 믹스를 낮춘다. 길이는 영상에 맞춘다.
- `--fresh`로 원본을 무시하고 다시 계산하거나 `--cpu`로 새 렌더의 장치를 지정할 수 있다. `--work`로 캐시 위치를 바꾼다. 새 장면을 만들기 전 디스크 여유를 확인한다.

## 새로운 이야기 쓰기

```sh
python3 shorts.py new star next.json
python3 shorts.py check next.json
python3 shorts.py still next.json --at 1.4 --quality draft
python3 shorts.py render next.json --quality draft
```

`next.json`을 텍스트 편집기로 연다. 장면을 처음부터 만들 때는 `scene`을 `signs`로 두고 `signs` 배열을 바꾼다. 아래는 집 앞에 떠오른 달과, 달까지 헤엄쳐 가는 물고기를 만드는 예다. 배열은 기존 3초 대본 일부를 교체하는 용도다. 카메라, 자막, 시선, 효과음도 새 이야기에 맞게 바꾼다.

```json
"signs": [
  {"shape":"moon", "color":"ffd26a", "keys":[
    [0,0.6,-1.4,0.42,0.58,0],
    [3,0.6,-1.4,2.9,0.58,-15]
  ]},
  {"shape":"fish", "color":"17fff0", "keys":[
    [0,-0.7,-1.6,0.45,0,0],
    [1,-0.7,-1.6,0.45,0.48,0],
    [3,0.05,-1.6,2.8,0.48,165]
  ]}
]
```

| 항목 | 한 줄의 의미 |
| --- | --- |
| `duration` | 초 단위 총길이. 영상은 가장 가까운 정수 프레임으로 맞춘다. |
| `style` | `neon`은 밤거리와 분홍 고양이, `day`는 주방과 줄무늬 고양이 |
| `signs[].keys` | [시각, X, Y, Z, 크기, 회전 각도]. 무대 중앙 X=0, 위는 +Z, 앞쪽은 −Y. 크기 0은 숨김. 모양은 bus, star, heart, bubble, moon, fish, umbrella, cloud, drop, bolt, music, gift 중 선택 |
| `paw` | signs에서만 [시각, 앞발 X, Y, Z, 뻗기 0~1]. 카메라에서 볼 때 오른쪽 앞발 |
| `acting` | [시각, 고개 좌우 각도, 숙이는 각도, 기울기, 몸을 앞에 내미는 정도, 동공 좌우, 동공 상하]. 기존 예시의 숫자 범위부터 시작 |
| `blinks` | [눈을 감는 중심 시각, 반쪽 길이]. 예를 들어 [1.0, 0.12]는 약 0.24초간 깜빡임 |
| `shots` | `at`부터 다음 컷까지. `eye` 카메라 위치, `aim` 보는 곳, `focus` 초점 위치, `width` 화면 너비, `fstop` 조리개. `to`에서 eye, aim, focus, width의 끝값을 지정 |
| `presses` | bell에서만 [벨을 누르는 시각, 개수, 떨어지기까지 지연]. 한 번에 여러 개면 0.083초씩 간격을 둔다. 네온 모드에서 `escape`를 넣으면 생선들이 차례대로 헤엄친다. |
| `captions` | start 이상 end 미만에 text를 표시한다. accent는 강조할 부분, y는 화면 위에서부터의 비율. 줄바꿈 한 번까지 사용 |
| `sounds` | at과 kind가 필수. gain은 상대 음량, pitch는 음높이 배수. stop은 length초만 음악을 쉬게 한다. |

빈 무대나 다른 소품이 필요하면 [render.py](studio/render.py)의 무대 설정과 장면 등록, [validate.py](studio/validate.py)의 허용값, [pipeline.py](studio/pipeline.py)의 캐시 키를 함께 확인한다. 컵의 교환 순서와 탭 시각은 [cups.py](studio/cups.py)의 `SWAPS`와 `TAPS`에 있다. 각 장면은 `build(script, actor)`에서 객체를 만들고 `update(t)`로 임의 시점의 상태를 계산한다.

## 실행 환경과 점검

- 이 Mac에서 Python 3.15, Blender 5.2.1 LTS의 Cycles와 Metal, FFmpeg 8.1.1 및 ffprobe, Swift, Apple SD 산돌고딕 Neo로 검증했다. Blender 5.2의 컴포지터 입력과 macOS 글꼴을 쓴다. Windows와 Linux는 미검증이다.
- 별도 pip 패키지, 계정, 클라우드 API는 사용하지 않는다. NumPy는 Blender 내장본이다. 도구 경로가 다르면 `BLENDER`, `FFMPEG`, `FFPROBE`, `SWIFT` 환경 변수에 각각 실행 파일의 절대 경로를 넣는다.
- `python3 -m unittest discover -s tests`로 타이밍, 프레임 수, 오디오, 편집기와 JSON의 일치 여부 등을 검사한다. 빛 번짐과 반사는 저샘플 화질에서 약간 흔들릴 수 있다.
- [neon.py](studio/neon.py)와 [signs.py](studio/signs.py)는 입체 곡선과 메시로 캐릭터와 소품을 만든다. 낮 장면도 별도 텍스처 이미지 없이 털 무늬와 눈을 생성한다.
- 컵의 기울기와 앞발 동작까지 보려면 `cups.json`의 `duration`을 9초 이상으로 늘린다. 샘플 JSON을 수정하면 HTML에 내장된 기본 대본은 별도로 동기화해야 한다.
