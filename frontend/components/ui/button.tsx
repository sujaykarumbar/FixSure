import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'
import type { ComponentProps } from 'react'
const buttonVariants = cva(
  'btn inline-flex items-center justify-center transition-all disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: { default: 'primary', outline: 'outline-btn', ghost: 'ghost', destructive: 'danger' },
      size: { default: 'regular', sm: 'small', lg: 'large' },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  },
)
export function Button({
  className,
  variant,
  size,
  asChild = false,
  ...props
}: ComponentProps<'button'> & VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : 'button'
  return (
    <Comp data-slot="button" className={cn(buttonVariants({ variant, size }), className)} {...props} />
  )
}
