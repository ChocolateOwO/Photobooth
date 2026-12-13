export type InstanceName = 'sandbox' | 'main'

/** Instance baked in at build time. Anything not explicitly "main" is treated as Sandbox. */
export const buildInstance: InstanceName = __PHOTOBOOTH_INSTANCE__ === 'main' ? 'main' : 'sandbox'
