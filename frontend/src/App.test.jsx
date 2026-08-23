import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import App from './App.jsx';

describe('App', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('未登入時渲染登入頁，含品牌標題與登入表單', () => {
    render(<App />);

    expect(screen.getByText('Employee Portal')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '登入' })).toBeInTheDocument();
  });
});
