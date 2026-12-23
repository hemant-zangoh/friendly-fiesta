import { enMessages } from './en'
import { hiMessages } from './hi'

export const locales = ['en', 'hi'] as const

export type Locale = (typeof locales)[number]
export type MessageKey = keyof typeof enMessages
export type Direction = 'ltr' | 'rtl'

export type MessageCatalog = Readonly<Record<MessageKey, string>>
export type MessageValues = Readonly<Record<string, string | number>>

export interface DocumentLocale {
  lang: Locale
  dir: Direction
}

export const defaultLocale: Locale = 'en'

const catalogs: Readonly<Record<Locale, MessageCatalog>> = {
  en: enMessages,
  hi: hiMessages,
}

const directions: Readonly<Record<Locale, Direction>> = {
  en: 'ltr',
  hi: 'ltr',
}

export function isLocale(value: unknown): value is Locale {
  return typeof value === 'string' && locales.some((locale) => locale === value)
}

export function resolveLocale(value?: unknown): Locale {
  return isLocale(value) ? value : defaultLocale
}

export function interpolate(message: string, values: MessageValues = {}): string {
  return message.replace(/\{([A-Za-z0-9_]+)\}/g, (placeholder, name: string) =>
    Object.hasOwn(values, name) ? String(values[name]) : placeholder,
  )
}

export function translate(
  locale: Locale,
  key: MessageKey,
  values?: MessageValues,
): string {
  return interpolate(catalogs[resolveLocale(locale)][key], values)
}

export function getDirection(locale: Locale = defaultLocale): Direction {
  return directions[locale]
}

export function getDocumentLocale(value?: unknown): DocumentLocale {
  const locale = resolveLocale(value)

  return {
    lang: locale,
    dir: getDirection(locale),
  }
}

export function applyDocumentLocale(
  value?: unknown,
  root: HTMLElement = document.documentElement,
): DocumentLocale {
  const documentLocale = getDocumentLocale(value)

  root.lang = documentLocale.lang
  root.dir = documentLocale.dir

  return documentLocale
}
