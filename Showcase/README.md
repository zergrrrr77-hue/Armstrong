# Showcase

에셋과 게임을 한눈에 보는 전시관입니다.

```bash
node Showcase/build.mjs   # 게임과 뷰어를 빌드해 Showcase/dist/에 모읍니다
cd games/ashen-edge && npx vite preview --outDir ../../Showcase/dist
```

`index.html`을 파일로 바로 열면 브라우저가 에셋을 막으므로 웹 서버로 엽니다. 새 게임을 전시하려면 `build.mjs`에 빌드 단계를, `index.html`에 사진과 링크를 더합니다. `title.woff2`는 이 페이지의 글자만 담은 고운바탕(OFL)입니다.
