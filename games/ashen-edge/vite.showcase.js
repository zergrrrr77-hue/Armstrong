// Showcase/build.mjs가 쓰는 설정: 게임과 에셋 뷰어를 함께 빌드한다.
export default { base: './', build: { chunkSizeWarningLimit: 1600, rollupOptions: { input: ['index.html', 'dev/warriors.html', 'dev/arena.html', 'dev/audio.html'] } } };
