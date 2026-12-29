# Asset Studio

- `pipeline/` 생성, 최적화, 내보내기 스크립트
- `characters/` 캐릭터 소스
- `rigging/` 스켈레톤 규격과 스키닝
- `animation/` 동작 제작, 리타기팅, 애니메이션 원칙의 적용
- `materials/` PBR 재질
- `research-only/` 재배포 제한 자료 (git 제외)

하위 폴더는 첫 파일이 들어갈 때 git에 나타납니다.

## 확인된 도구

Blender 5.3.1을 Python 3.13에서 `pip install bpy`로 설치해 Cycles CPU 렌더링과 glTF 내보내기를 확인했습니다. 이 빌드에는 Draco와 MeshOptimizer 라이브러리가 없어서 압축은 내보낸 뒤 `gltf-transform`으로 할 계획입니다.
