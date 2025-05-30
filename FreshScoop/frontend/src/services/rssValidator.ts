import { apiService } from './api';

// This service provides more robust RSS validation in the frontend
// ideally this should be done server-side, but we can add some protections here

/**
 * Validates an RSS feed by calling the backend validation service
 * @param url The URL to validate
 * @returns A promise that resolves to the validation result
 */
export const validateRssFeed = async (url: string) => {
  try {
    // Basic URL format validation
    try {
      new URL(url);
    } catch (e) {
      return {
        valid: false,
        message: 'Invalid URL format. Please include http:// or https:// prefix.'
      };
    }
    
    // Use backend validation service
    const response = await apiService.validateRssFeed(url);
    
    // Handle new response format with is_valid property
    if ('is_valid' in response) {
      // New response format
      return {
        valid: response.is_valid,
        message: 'error' in response && response.error ? response.error : 'RSS feed validation successful',
        feed_type: 'feed_type' in response ? response.feed_type : undefined,
        entry_count: 'item_count' in response ? response.item_count : undefined,
        exists_in_database: false // This information would need to come from the backend
      };
    }
    
    // Fallback for old response format
    return response;
  } catch (error) {
    console.error('Error validating RSS feed:', error);
    return {
      valid: false,
      message: error instanceof Error ? error.message : 'An error occurred while validating the feed'
    };
  }
};

export default {
  validateRssFeed
}; 