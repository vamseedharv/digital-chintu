import { AnimatePresence, motion } from 'framer-motion'
import { useTranslation } from '../../i18n/useTranslation'
import { NavLinks } from './NavLinks'

export interface MenuBarProps {
  id: string
  open: boolean
  onClose: () => void
}

// The reference design's own toggle-revealed nav, adopted directly: hidden
// by default (`showNav: false` in the source mockup) on every screen size,
// not just mobile — there is no persistent sidebar in the reference at
// all. AppShell's sparkle button toggles `open`; this renders nothing
// until then, then expands as a full-width bar between the header and the
// page content (pushing it down), matching the reference's own "Screens"
// bar occupying real layout space rather than floating over content.
export function MenuBar({ id, open, onClose }: MenuBarProps) {
  const { t } = useTranslation()

  return (
    <AnimatePresence initial={false}>
      {open && (
        // `opacity`/`y` only — not `height`. Framer Motion's `height: 'auto'`
        // animation measures the content's height once and interpolates
        // pixel values toward it, but combined with `overflow-hidden` and
        // flex-wrap content it can get stuck part-way (observed: settling
        // at ~2px), clipping the nav links to an unclickable sliver. This
        // is simpler and can't have that failure mode.
        <motion.nav
          id={id}
          aria-label={t('nav.primary')}
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.15 }}
          className="glass shrink-0 border-b"
        >
          <div className="flex flex-wrap items-center gap-2 px-6 py-4">
            <span className="mr-1 shrink-0 font-mono text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
              {t('nav.menuLabel')}
            </span>
            <NavLinks onNavigate={onClose} />
          </div>
        </motion.nav>
      )}
    </AnimatePresence>
  )
}
