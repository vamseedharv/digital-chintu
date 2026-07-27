import { useContext } from 'react'
import { MediaControllerContext } from './MediaControllerContext'

export function useMediaControllerContext() {
  const context = useContext(MediaControllerContext)
  if (!context) {
    throw new Error('useMediaControllerContext must be used within a MediaControllerProvider')
  }
  return context
}
