# 캐릭터 만들기

주인공과 재의 검객은 모두 코드로 만듭니다. 결과는 `games/ashen-edge/public/assets/warriors/`와 `src/view/warrior-rig.ts`에 쓰입니다.

## 다시 만들기

```sh
pip install bpy scipy pillow                      # Python 3.13
git clone https://github.com/makehumancommunity/mpfb2
export MPFB_DATA=$PWD/mpfb2/src/mpfb/data
python asset-studio/pipeline/textures.py          # 천과 가죽 결 사진 (처음 한 번)
python asset-studio/pipeline/build.py player
python asset-studio/pipeline/build.py boss
```

한 명에 1분 30초쯤 걸립니다. `build.py boss 2`처럼 단계를 주면 앞 단계의 캐시를 씁니다. 0은 모양부터, 1은 아틀라스와 AO부터, 2는 재질부터, 3은 천 텍스처부터입니다. 캐시 자리는 `CHAR_CACHE`, 사진 자리는 `PH_TEX`로 바꿉니다. `warrior-rig.ts`는 두 캐릭터를 모두 만든 뒤에 갱신됩니다.

## 파일

- `boss.py`, `player.py`: 갑옷과 옷의 모양, 천 격자, 찢긴 천 무늬
- `props.py`: 칼, 칼집, 향로
- `drapes.py`: 실행 중에 흔들리는 천의 격자와 텍스처 배치
- `../pipeline/human.py`, `rigbody.py`: MakeHuman 몸을 게임 뼈대 33개로 옮긴다
- `../pipeline/kit.py`: 말린 가장자리가 있는 판금, 끈, 못 같은 기본 부품
- `../pipeline/cloth.py`: 두건과 숄을 갑옷 위에 떨어뜨리는 천 계산
- `../pipeline/atlas.py`, `surface.py`: UV 배치, AO, 재질 칠하기
- `../pipeline/glb.py`, `build.py`: 내보내기

좌표는 glTF와 같습니다. 위가 +Y, 앞이 +Z, 캐릭터의 왼쪽이 +X이며 단위는 m입니다. 뼈는 모두 뿌리의 자식이고 기본 회전이 없습니다.

`npm run dev`를 켜고 `/dev/warriors.html`에서 모든 동작을 볼 수 있습니다.
