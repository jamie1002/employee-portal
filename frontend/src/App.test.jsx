import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import App from './App.jsx';

describe('App', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('渲染標題與說明文字', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      json: () => Promise.resolve({ status: 'ok', database: 'connected', serverTime: 'now' }),
    });

    render(<App />);

    expect(screen.getByText('Employee Portal')).toBeInTheDocument();
    expect(screen.getByText('企業員工管理與出勤系統')).toBeInTheDocument();
  });
});
