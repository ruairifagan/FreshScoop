// We can't resolve some TS issues without type definitions, so using ts-ignore for critical parts
// @ts-ignore - Missing module declarations
import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
// Correct import syntax for named export
import { authService } from './auth';

// @ts-ignore - Missing process declaration
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8090';

const apiClient = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000, // 15 seconds timeout
});

// Add auth token to all requests if available
apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = authService.getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor to handle token refresh
apiClient.interceptors.response.use(
  (response) => {
    return response;
  },
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig;
    
    if (!error.response) {
      return Promise.reject(
        new Error(`Connection failed: ${error.message}. Check your network and try again.`)
      );
    }
    
    // If we get a 401 Unauthorized, try to refresh the token
    if (error.response.status === 401 && !(originalRequest as any)._retry) {
      (originalRequest as any)._retry = true;
      
      try {
        // Try to refresh the token
        const refreshed = await authService.refreshSession();
        
        if (refreshed) {
          // If refresh successful, update token and retry
          const token = authService.getToken();
          originalRequest.headers.Authorization = `Bearer ${token}`;
          return axios(originalRequest);
        } else {
          // If refresh fails, logout
          authService.logout();
          return Promise.reject(new Error('Your session expired. Please log in again.'));
        }
      } catch (refreshError) {
        // Refresh error, logout
        authService.logout();
        return Promise.reject(refreshError);
      }
    }
    
    return Promise.reject(error);
  }
);

export interface Organization {
  id: number;
  name: string;
  description?: string;
  website?: string;
  region?: string;
  created_at: string;
}

// Helper function to get logo URL from organization ID
export function getOrganizationLogoUrl(id: number): string {
  // Add a timestamp to prevent caching
  return `${API_URL}/api/organizations/${id}/logo?t=${new Date().getTime()}`;
}

export interface Feed {
  id: number;
  title: string;
  url: string;
  description?: string;
  icon_url?: string;
  category?: string;
  organization_id?: number;
  organization?: Organization;
  last_fetched?: string;
  created_at: string;
  is_active: boolean;
}

export interface Article {
  id: number;
  title: string;
  url: string;
  author?: string;
  description?: string;
  content?: string;
  summary?: string;
  published_at?: string;
  image_url?: string;
  feed_id: number;
  created_at: string;
  categories?: string; // JSON string containing category information
  
  // Summary and analysis fields
  newspaper3k_summary?: string;
  flant5_summary?: string;
  flant5_sentiment?: string;
  flant5_bias?: string;
  
  // Topic information
  topics?: Array<{
    id: number;
    name: string;
    description?: string;
    category?: string;
    is_trending?: boolean;
  }>;
  
  // Trending topic information
  trending_topics?: Array<{
    id: number;
    name: string;
    description?: string;
    keywords?: any;
    score?: number;
    topic_type?: string;
    parent_topic_id?: number;
    created_at?: string;
    is_trending?: boolean;
  }>;
  
  // For related articles
  relevance_score?: number;
}

export interface ArticleList {
  items: Article[];
  total: number;
  page: number;
  pages: number;
}

export interface FeedCreateParams {
  title: string;
  url: string;
  description?: string;
  category?: string;
  organization_type: 'new' | 'existing';
  organization_id?: string | number;
  organization_name?: string;
}

export const apiService = {
  // Organizations
  async getOrganizations() {
    try {
      const response = await apiClient.get<Organization[]>('/api/organizations');
      return response.data;
    } catch (error) {
      console.error("Error fetching organizations:", error);
      return [];
    }
  },
  
  async getOrganization(id: number) {
    try {
      const response = await apiClient.get<Organization>(`/api/organizations/${id}`);
      return response.data;
    } catch (error) {
      console.error(`Error fetching organization with ID ${id}:`, error);
      throw error;
    }
  },
  
  async getFeedsByOrganization(organizationId: number, includeInactive = false): Promise<Feed[]> {
    const isAdmin = authService.isAdmin();

    try {
      const response = await apiClient.get<Feed[]>(`/api/feeds/`, {
        params: {
          organization_id: organizationId,
          include_inactive: isAdmin && includeInactive
        }
      });
      return response.data;
    } catch (error) {
      console.error(`Error fetching feeds for organization ${organizationId}:`, error);
      throw error; 
    }
  },
  
  async updateFeed(feedId: number, data: Partial<FeedCreateParams>) {
    try {
      const response = await apiClient.put<Feed>(`/api/feeds/${feedId}`, data);
      return response.data;
    } catch (error) {
      console.error(`Error updating feed with ID ${feedId}:`, error);
      throw error;
    }
  },
  
  async deleteFeed(feedId: number) {
    try {
      const response = await apiClient.delete(`/api/feeds/${feedId}`);
      return response.data;
    } catch (error) {
      console.error(`Error deleting feed with ID ${feedId}:`, error);
      throw error;
    }
  },
  
  async updateOrganization(orgId: number, data: Partial<{ name: string; description?: string; website?: string; region?: string; }>) {
    try {
      // Create FormData for the with-logo endpoint
      const formData = new FormData();
      
      // Name is required
      formData.append('name', data.name || '');
      
      // Optional fields
      if (data.description !== undefined) {
        formData.append('description', data.description);
      }
      
      if (data.website !== undefined) {
        formData.append('website', data.website);
      }
      
      if (data.region !== undefined) {
        formData.append('region', data.region);
      }
      
      const response = await apiClient.put<Organization>(
        `/api/organizations/${orgId}/with-logo`, 
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        }
      );
      
      return response.data;
    } catch (error) {
      console.error(`Error updating organization with ID ${orgId}:`, error);
      throw error;
    }
  },
  
  async deleteOrganization(orgId: number) {
    try {
      const response = await apiClient.delete(`/api/organizations/${orgId}`);
      return response.data;
    } catch (error) {
      console.error(`Error deleting organization with ID ${orgId}:`, error);
      throw error;
    }
  },
  
  async updateOrganizationWithLogo(orgId: number, formData: FormData) {
    try {
      const response = await apiClient.put<Organization>(
        `/api/organizations/${orgId}/with-logo`, 
        formData, 
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        }
      );
      return response.data;
    } catch (error) {
      console.error(`Error updating organization with logo, ID ${orgId}:`, error);
      throw error;
    }
  },
  
  async createOrganization(data: { name: string; description?: string; website?: string; }) {
    const response = await apiClient.post<Organization>('/api/organizations', data);
    return response.data;
  },
  
  async createOrganizationWithLogo(formData: FormData) {
    try {
      const response = await apiClient.post<Organization>('/api/organizations/with-logo', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      return response.data;
    } catch (error) {
      console.error('Error creating organization with logo:', error);
      throw error;
    }
  },
  
  async checkOrganizationNameExists(name: string) {
    try {
      const response = await apiClient.get<{exists: boolean}>(`/api/organizations/validation/check-name?name=${encodeURIComponent(name)}`);
      return response.data.exists;
    } catch (error) {
      console.error("Error checking organization name:", error);
      throw new Error("Could not verify organization name. Please try again.");
    }
  },
  
  // Feeds
  async getFeeds(includeInactive: boolean = false): Promise<Feed[]> {
    const url = includeInactive 
      ? '/api/feeds?include_inactive=true'
      : '/api/feeds';
    
    const response = await apiClient.get<Feed[]>(url);
    return response.data;
  },
  
  async getFeed(id: number) {
    const response = await apiClient.get<Feed>(`/api/feeds/${id}`);
    return response.data;
  },
  
  // User Feeds
  async getUserFeeds(): Promise<Feed[]> {
    try {
      const response = await apiClient.get<Feed[]>('/api/user/feeds');
      return response.data;
    } catch (error) {
      console.error('Error fetching user feeds:', error);
      return [];
    }
  },
  
  async followFeed(feedId: number): Promise<void> {
    try {
      await apiClient.post(`/api/user/feeds/${feedId}`);
    } catch (error) {
      console.error(`Error following feed ${feedId}:`, error);
      throw error;
    }
  },
  
  async unfollowFeed(feedId: number): Promise<void> {
    try {
      await apiClient.delete(`/api/user/feeds/${feedId}`);
    } catch (error) {
      console.error(`Error unfollowing feed ${feedId}:`, error);
      throw error;
    }
  },
  
  async createFeed(data: FeedCreateParams) {
    try {
      const token = authService.getToken();
      const response = await apiClient.post<Feed>('/api/feeds/with-organization', data, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });
      
      return response.data;
    } catch (error) {
      console.error('Error creating feed:', error);
      
      if (axios.isAxiosError(error) && error.response?.status === 401) {
        throw new Error('Your session has expired. Please log in again.');
      }
      
      throw error;
    }
  },
  
  async checkFeedTitleExists(title: string, organizationId?: string | number) {
    try {
      const url = organizationId 
        ? `/api/feeds/validation/check-title?title=${encodeURIComponent(title)}&organization_id=${organizationId}`
        : `/api/feeds/validation/check-title?title=${encodeURIComponent(title)}`;
        
      const response = await apiClient.get<{exists: boolean}>(url);
      return response.data.exists;
    } catch (error) {
      throw new Error("Could not verify feed title. Please try again.");
    }
  },
  
  async checkFeedUrlExists(url: string) {
    try {
      const response = await apiClient.get<{exists: boolean}>(`/api/feeds/validation/check-url?url=${encodeURIComponent(url)}`);
      return response.data.exists;
    } catch (error) {
      throw new Error("Could not verify feed URL. Please try again.");
    }
  },
  
  async validateRssFeed(url: string) {
    try {
      const response = await apiClient.post<{
        is_valid: boolean;
        title?: string;
        feed_type?: string;
        item_count?: number;
        error?: string;
      }>('/api/feeds/validation/validate-rss', { url });
      
      return response.data;
    } catch (error) {
      // Handle different error scenarios
      if (axios.isAxiosError(error)) {
        if (!error.response) {
          return { is_valid: false, error: "Network error. Check the URL and try again." };
        }
        
        if (error.response.status === 400) {
          return { is_valid: false, error: error.response.data.detail || "Invalid feed URL" };
        }
        
        return { is_valid: false, error: "Failed to validate feed. Please try again." };
      }
      
      return { is_valid: false, error: "Unknown error validating feed." };
    }
  },
  
  async getArticles(page: number = 1, limit: number = 10, feedId?: number): Promise<ArticleList> {
    try {
      // Calculate skip for pagination
      const skip = (page - 1) * limit;
      
      // Build parameters
      const params: any = { skip, limit };
      if (feedId) {
        params.feed_id = feedId;
      }
      
      const response = await apiClient.get<ArticleList>('/api/articles/', { params });
      return response.data;
    } catch (error) {
      console.error('Error fetching articles:', error);
      // Return empty results on error
      return { items: [], total: 0, page: 1, pages: 1 };
    }
  },
  
  async searchArticles(query: string, page: number = 1, limit: number = 10): Promise<ArticleList> {
    try {
      // Calculate skip for pagination
      const skip = (page - 1) * limit;
      
      const response = await apiClient.get<ArticleList>('/api/articles/search', {
        params: {
          q: query,
          skip,
          limit
        }
      });
      
      return response.data;
    } catch (error) {
      console.error('Error searching articles:', error);
      return { items: [], total: 0, page: 1, pages: 1 };
    }
  },
  
  async getArticle(id: number): Promise<Article | null> {
    try {
      const response = await apiClient.get<Article>(`/api/articles/${id}`);
      return response.data;
    } catch (error) {
      console.error(`Error fetching article ${id}:`, error);
      return null;
    }
  },
  
  async getRelatedArticles(articleId: number, limit: number = 10): Promise<ArticleList> {
    try {
      const response = await apiClient.get<ArticleList>(`/api/articles/${articleId}/related`, {
        params: { limit }
      });
      
      return response.data;
    } catch (error) {
      console.error(`Error fetching related articles for ${articleId}:`, error);
      return { items: [], total: 0, page: 1, pages: 1 };
    }
  },
  
  async getArticlesByFeed(feedId: number, page: number = 1, limit: number = 10): Promise<ArticleList> {
    return this.getArticles(page, limit, feedId);
  },
  
  async toggleFeedActiveState(feedId: number, isActive: boolean): Promise<Feed> {
    try {
      const response = await apiClient.put<Feed>(`/api/feeds/${feedId}/active-state`, {
        is_active: isActive
      });
      return response.data;
    } catch (error) {
      console.error(`Error toggling feed active state for feed ${feedId}:`, error);
      throw error;
    }
  },
  
  async getOrganizationFeeds(
    organizationId: number,
    includeInactive = false
  ): Promise<Feed[]> {
    try {
      const response = await apiClient.get<Feed[]>(`/api/feeds/`, {
        params: {
          organization_id: organizationId,
          include_inactive: includeInactive
        }
      });
      return response.data;
    } catch (error) {
      console.error(`Error fetching feeds for organization ${organizationId}:`, error);
      return [];
    }
  },
  
  getEndpointUrl(path: string): string {
    return `${API_URL}${path}`;
  }
};

export default apiService;