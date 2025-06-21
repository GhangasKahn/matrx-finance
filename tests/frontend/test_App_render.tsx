import { describe, it } from 'vitest';
import { render } from '@testing-library/react';
import App from '../../frontend/src/App';

describe('App', () => {
  it('renders without crashing', () => {
    render(<App />);
  });
});
