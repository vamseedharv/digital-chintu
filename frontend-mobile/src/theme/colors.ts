export interface Palette {
  background: string;
  surface: string;
  text: string;
  textMuted: string;
  border: string;
  accent: string;
  danger: string;
  success: string;
}

export const lightPalette: Palette = {
  background: '#f5f6fa',
  surface: '#ffffff',
  text: '#14151a',
  textMuted: '#6b7280',
  border: '#e2e4ea',
  accent: '#4f6bf6',
  danger: '#e0483e',
  success: '#22a06b',
};

export const darkPalette: Palette = {
  background: '#101114',
  surface: '#1b1d22',
  text: '#f2f3f7',
  textMuted: '#9aa0ab',
  border: '#2a2d34',
  accent: '#7b93ff',
  danger: '#ff6b61',
  success: '#3ecf8e',
};
