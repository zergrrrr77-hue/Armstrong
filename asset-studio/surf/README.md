# 서퍼와 숏보드 만들기

`games/blue-room`의 서퍼, 숏보드, 텍스처를 코드로 만듭니다. 사진은 쓰지 않습니다.

```sh
pip install bpy scipy pillow                      # Python 3.13
git clone https://github.com/makehumancommunity/mpfb2
export MPFB_DATA=$PWD/mpfb2/src/mpfb/data
python asset-studio/surf/build.py                 # 전부 (약 1분)
python asset-studio/surf/build.py 1               # 텍스처만 다시
```

결과는 `games/blue-room/public/assets/rider/`와 `games/blue-room/src/view/rider-rig.ts`에 쓰입니다. 중간 결과의 자리는 `CHAR_CACHE`로 바꿉니다.

- `rig.py`: MakeHuman 인체의 체형과 얼굴, 게임용 뼈대 62개
- `body.py`: 맨살, 보드쇼츠, 머리, 손, 발을 나누고 삼각형을 줄인다. 볕에 바랜 덥수룩한 머리와 리쉬 고리
- `flair.py`: 선글라스, 콧수염, 반다나, 비즈 팔찌, 타투 도안. 몸 텍스처가 좌우 거울이라 타투는 `rider_ink.webp`에 따로 담는다(R 왼쪽, G 오른쪽)
- `sheet.py`: UV를 1024 한 장에 채운다. 오른쪽 몸, 손, 발, 눈은 왼쪽 자리를 함께 쓴다
- `board.py`: 숏보드의 윤곽, 로커, 두께, 핀. 데크 높이는 발을 붙이는 계산에도 쓰인다
- `paint.py`: 근육의 골, 피부, 보드쇼츠 무늬, 머리카락, 보드 그림

좌표는 glTF와 같습니다. 캐릭터는 +Y가 위, +Z가 앞, +X가 왼쪽이고, 보드는 +X가 노즈입니다. `/dev/rider.html`에서 모든 동작을 볼 수 있습니다.
