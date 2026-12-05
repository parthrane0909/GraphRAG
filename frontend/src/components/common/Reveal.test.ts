import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import Reveal from './Reveal.vue'

describe('Reveal', () => {
  it('renders slot content', () => {
    const w = mount(Reveal, { slots: { default: '<p>hello</p>' } })
    expect(w.text()).toContain('hello')
  })
})
