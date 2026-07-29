import { useContext } from 'react'
import { AdminAuthContext } from './AdminAuthContext'

export function useAdminAuthContext() {
  const context = useContext(AdminAuthContext)
  if (!context) {
    throw new Error('useAdminAuthContext must be used within an AdminAuthProvider')
  }
  return context
}
