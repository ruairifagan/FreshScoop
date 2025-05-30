import { useState, useEffect } from 'react';

// This hook delays updating a value until the user stops typing
// It's useful for search inputs to avoid making API calls on every keystroke
export function useDebounce<T>(value: T, delay: number): T {
  // Store the debounced value
  const [debouncedValue, setDebouncedValue] = useState<T>(value);

  // Update the debounced value when the real value changes
  useEffect(() => {
    // Create a timeout that will update the debounced value after the delay
    const timeoutId = setTimeout(() => {
      // Update the debounced value with the current actual value
      setDebouncedValue(value);
      
      // Log when the value updates (for debugging)
      console.log('Debounced value updated:', value);
    }, delay);

    // This cleanup function runs when the component unmounts
    // or when the value or delay changes
    // It cancels any pending timeout to prevent memory leaks
    return () => {
      clearTimeout(timeoutId);
    };
  }, [value, delay]); // Only re-run if value or delay changes

  // Return the debounced value
  return debouncedValue;
} 