import '@testing-library/jest-dom/vitest'

// jsdom does not implement matchMedia; ThemeProvider relies on it to detect
// the user's OS color-scheme preference.
if (!window.matchMedia) {
  window.matchMedia = (query: string): MediaQueryList =>
    ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }) as MediaQueryList
}

// jsdom's HTMLMediaElement throws "Not implemented" for play()/pause()/load()
// — useConversation.ts (Conversation UI's TTS playback) calls audio.play()
// directly, so tests need these to be inert no-ops instead of throwing.
window.HTMLMediaElement.prototype.play = () => Promise.resolve()
window.HTMLMediaElement.prototype.pause = () => {}
window.HTMLMediaElement.prototype.load = () => {}

// jsdom does not implement URL.createObjectURL/revokeObjectURL at all —
// same TTS playback path needs these to exist.
if (!URL.createObjectURL) {
  URL.createObjectURL = () => 'blob:mock-url'
}
if (!URL.revokeObjectURL) {
  URL.revokeObjectURL = () => {}
}
