import { useColorScheme } from 'react-native';
import { Palette, darkPalette, lightPalette } from './colors';

export function useAppTheme(): { colors: Palette; isDark: boolean } {
  const isDark = useColorScheme() === 'dark';
  return { colors: isDark ? darkPalette : lightPalette, isDark };
}
