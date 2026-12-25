import 'react'

declare module 'react' {
  interface CSSProperties {
    /** Colour that identifies a fragment. */
    '--marker'?: string
  }
}
