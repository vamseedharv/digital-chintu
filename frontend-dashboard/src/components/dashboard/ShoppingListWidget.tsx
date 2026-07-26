import { useState } from 'react'
import type { FormEvent } from 'react'
import { ShoppingCart, Trash2 } from 'lucide-react'
import type { ShoppingItemResponse } from '../../api/shopping'
import { useShoppingList } from '../../api/useShoppingList'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const FIELD_CLASSES =
  'min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50'

interface ShoppingItemRowProps {
  item: ShoppingItemResponse
  onToggleComplete: (id: number, completed: boolean) => void
  onDelete: (id: number) => void
  onSave: (id: number, name: string, quantity: string | null) => void
}

function ShoppingItemRow({ item, onToggleComplete, onDelete, onSave }: ShoppingItemRowProps) {
  const { t } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [draftName, setDraftName] = useState(item.name)
  const [draftQuantity, setDraftQuantity] = useState(item.quantity ?? '')

  const startEditing = () => {
    setDraftName(item.name)
    setDraftQuantity(item.quantity ?? '')
    setEditing(true)
  }

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = draftName.trim()
    if (!trimmed) return
    onSave(item.id, trimmed, draftQuantity.trim() || null)
    setEditing(false)
  }

  if (editing) {
    return (
      <li>
        <form onSubmit={handleSave} className="flex flex-wrap items-center gap-2">
          <input
            value={draftName}
            onChange={(event) => setDraftName(event.target.value)}
            aria-label={t('dashboard.shopping.editNameLabel')}
            className={`flex-1 ${FIELD_CLASSES}`}
          />
          <input
            value={draftQuantity}
            onChange={(event) => setDraftQuantity(event.target.value)}
            placeholder={t('dashboard.shopping.quantityPlaceholder')}
            aria-label={t('dashboard.shopping.editQuantityLabel')}
            className={`w-28 ${FIELD_CLASSES}`}
          />
          <Button type="submit" size="sm">
            {t('common.save')}
          </Button>
          <Button type="button" size="sm" variant="secondary" onClick={() => setEditing(false)}>
            {t('dashboard.shopping.cancel')}
          </Button>
        </form>
      </li>
    )
  }

  return (
    <li className="flex items-center gap-3">
      <input
        type="checkbox"
        checked={item.completed}
        onChange={(event) => onToggleComplete(item.id, event.target.checked)}
        aria-label={t('dashboard.shopping.markComplete', { name: item.name })}
        className="h-4 w-4 shrink-0 rounded border-slate-300 text-brand-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700"
      />
      <button
        type="button"
        onClick={startEditing}
        aria-label={t('dashboard.shopping.edit', { name: item.name })}
        className="min-w-0 flex-1 text-left"
      >
        <Text className={item.completed ? 'truncate line-through' : 'truncate'}>
          {item.name}
          {item.quantity && (
            <span className="ml-1.5 text-slate-500 dark:text-slate-400">({item.quantity})</span>
          )}
        </Text>
      </button>
      <button
        type="button"
        onClick={() => onDelete(item.id)}
        aria-label={t('dashboard.shopping.delete', { name: item.name })}
        className="shrink-0 text-slate-400 hover:text-red-600 dark:hover:text-red-400"
      >
        <Trash2 className="h-4 w-4" aria-hidden="true" />
      </button>
    </li>
  )
}

// 020_Shopping_List's dashboard entry point — a real, functioning widget
// replacing the PlaceholderWidget that stood in for it. Items can also be
// added by voice ("add milk to the shopping list", see
// backend/app/services/builtin_intents.py's add_to_shopping_list intent)
// — this widget just reflects whatever's in the shared list either way.
export function ShoppingListWidget() {
  const { t } = useTranslation()
  const { state, create, update, remove } = useShoppingList()
  const [name, setName] = useState('')
  const [quantity, setQuantity] = useState('')

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) return
    void create({ name: trimmed, quantity: quantity.trim() || null })
    setName('')
    setQuantity('')
  }

  return (
    <WidgetCard icon={ShoppingCart} title={t('dashboard.shopping.title')}>
      <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
        <input
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder={t('dashboard.shopping.namePlaceholder')}
          aria-label={t('dashboard.shopping.formNameLabel')}
          className={`flex-1 ${FIELD_CLASSES}`}
        />
        <input
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
          placeholder={t('dashboard.shopping.quantityPlaceholder')}
          aria-label={t('dashboard.shopping.quantityLabel')}
          className={`w-28 ${FIELD_CLASSES}`}
        />
        <Button type="submit" disabled={!name.trim()}>
          {t('dashboard.shopping.add')}
        </Button>
      </form>

      <div className="mt-3">
        {/* No role="alert" here — HealthStatus already raises its own
            alert when the backend is broadly unreachable; see
            RemindersWidget's/TodoWidget's identical reasoning. */}
        {state.kind === 'error' && <Text variant="muted">{t('dashboard.shopping.loadError')}</Text>}

        {state.kind === 'success' && state.data.length === 0 && (
          <Text variant="muted">{t('dashboard.shopping.empty')}</Text>
        )}

        {state.kind === 'success' && state.data.length > 0 && (
          <ul className="space-y-3">
            {state.data.map((item) => (
              <ShoppingItemRow
                key={item.id}
                item={item}
                onToggleComplete={(id, completed) => void update(id, { completed })}
                onDelete={(id) => void remove(id)}
                onSave={(id, newName, newQuantity) =>
                  void update(id, { name: newName, quantity: newQuantity })
                }
              />
            ))}
          </ul>
        )}
      </div>
    </WidgetCard>
  )
}
