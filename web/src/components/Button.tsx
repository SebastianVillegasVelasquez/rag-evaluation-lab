import './Button.css'

import type { ComponentProps } from 'react'

type ButtonProps = ComponentProps<'button'> & { primary?: boolean }

export function Button({
  primary = false,
  type = 'button',
  ...props
}: ButtonProps) {
  const className = primary ? 'button button-primary' : 'button'
  return <button className={className} type={type} {...props} />
}
