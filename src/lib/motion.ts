import type { Transition, Variants } from 'motion/react';

export const IOS_SPRING_PILL: Transition = {
  type: 'spring',
  stiffness: 360,
  damping: 25,
  mass: 0.9,
};

export const IOS_SPRING_FLUID: Transition = {
  type: 'spring',
  stiffness: 310,
  damping: 26,
  mass: 0.92,
};

export const IOS_SPRING_SNAPPY: Transition = {
  type: 'spring',
  stiffness: 460,
  damping: 30,
  mass: 0.8,
};

export const IOS_SPRING_GENTLE: Transition = {
  type: 'spring',
  stiffness: 250,
  damping: 24,
  mass: 1,
};

export const tabSlideVariants: Variants = {
  enter: (direction: number) => ({
    opacity: 0,
    x: direction > 0 ? 28 : direction < 0 ? -28 : 0,
    scale: 0.97,
    filter: 'blur(6px)',
  }),
  center: {
    opacity: 1,
    x: 0,
    scale: 1,
    filter: 'blur(0px)',
    transition: IOS_SPRING_FLUID,
  },
  exit: (direction: number) => ({
    opacity: 0,
    x: direction > 0 ? -22 : direction < 0 ? 22 : 0,
    scale: 0.97,
    filter: 'blur(5px)',
    transition: {
      duration: 0.16,
      ease: [0.32, 0.72, 0, 1],
    },
  }),
};

// Liquid-emerging ("вытекающая") animation flowing downward from a parent control
export const liquidFlowDownVariants: Variants = {
  hidden: {
    opacity: 0,
    y: -18,
    scale: 0.92,
    filter: 'blur(8px)',
  },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    filter: 'blur(0px)',
    transition: {
      ...IOS_SPRING_FLUID,
      staggerChildren: 0.055,
      delayChildren: 0.04,
    },
  },
  exit: {
    opacity: 0,
    y: -14,
    scale: 0.94,
    filter: 'blur(6px)',
    transition: {
      duration: 0.18,
      ease: [0.32, 0.72, 0, 1],
    },
  },
};

export const liquidFlowChildVariants: Variants = {
  hidden: {
    opacity: 0,
    y: -10,
    scale: 0.96,
    filter: 'blur(4px)',
  },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    filter: 'blur(0px)',
    transition: IOS_SPRING_FLUID,
  },
};
