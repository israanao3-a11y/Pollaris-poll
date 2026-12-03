import { useState } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import BipolarSpectrum from '../components/BipolarSpectrum';

function ControlledSpectrum(props) {
  const [val, setVal] = useState(props.initialValue ?? 50);
  const [exp, setExp] = useState('');
  return (
    <BipolarSpectrum
      leftLabel={props.leftLabel ?? 'Télétravail'}
      rightLabel={props.rightLabel ?? 'Présentiel'}
      min={props.min ?? 0}
      max={props.max ?? 100}
      value={val}
      onChange={setVal}
      explanation={exp}
      onExplanationChange={setExp}
      {...props}
    />
  );
}

describe('BipolarSpectrum', () => {
  it('renders labels, midpoint, and live value pill', () => {
    render(<ControlledSpectrum initialValue={65} />);
    expect(screen.getByText('Télétravail')).toBeInTheDocument();
    expect(screen.getByText('Présentiel')).toBeInTheDocument();
    expect(screen.getByTestId('spectrum-value-pill')).toHaveTextContent('65 / 100');
    const slider = screen.getByRole('slider');
    expect(slider).toHaveAttribute('aria-valuemin', '0');
    expect(slider).toHaveAttribute('aria-valuemax', '100');
    expect(slider).toHaveAttribute('aria-valuenow', '65');
  });

  it('supports keyboard navigation (arrows, Home, End) and clamps bounds', () => {
    render(<ControlledSpectrum initialValue={50} min={10} max={90} />);
    const slider = screen.getByRole('slider');

    fireEvent.keyDown(slider, { key: 'ArrowRight' });
    expect(slider).toHaveAttribute('aria-valuenow', '51');

    fireEvent.keyDown(slider, { key: 'ArrowLeft' });
    expect(slider).toHaveAttribute('aria-valuenow', '50');

    fireEvent.keyDown(slider, { key: 'End' });
    expect(slider).toHaveAttribute('aria-valuenow', '90');

    // Cannot exceed max
    fireEvent.keyDown(slider, { key: 'ArrowRight' });
    expect(slider).toHaveAttribute('aria-valuenow', '90');

    fireEvent.keyDown(slider, { key: 'Home' });
    expect(slider).toHaveAttribute('aria-valuenow', '10');

    // Cannot go below min
    fireEvent.keyDown(slider, { key: 'ArrowLeft' });
    expect(slider).toHaveAttribute('aria-valuenow', '10');
  });

  it('does not update value when mode is readonly', () => {
    render(<ControlledSpectrum initialValue={40} mode="readonly" />);
    const slider = screen.getByRole('slider');
    fireEvent.keyDown(slider, { key: 'ArrowRight' });
    expect(slider).toHaveAttribute('aria-valuenow', '40');
    expect(slider).toHaveAttribute('aria-readonly', 'true');
  });
});
