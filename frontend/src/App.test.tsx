import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import App from './App';

describe('AETHER App', () => {
  it('renders platform title and pipeline readiness cards', () => {
    render(<App />);
    expect(screen.getByRole('heading', { name: /AETHER/i })).toBeInTheDocument();
    expect(screen.getByText(/NavIC Receiver Pipeline/i)).toBeInTheDocument();
    expect(screen.getByText(/AI & Geospatial Workers/i)).toBeInTheDocument();
  });
});
