import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['{shared,staff,web}/src/**/*.test.{ts,tsx}'],
  },
});
