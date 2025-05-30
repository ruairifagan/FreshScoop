import axios from 'axios';
import { authService } from './auth';

// Use the same API_URL configuration as other services
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8090';

export interface TopicResponse {
  topic: Topic;
  is_trending_topic: boolean;
}

export interface Topic {
  id: number;
  name: string;
  description: string | null;
  is_trending_topic?: boolean;
}

export interface TopicListResponse {
  items: Topic[];
  total: number;
  page: number;
  pages: number;
}

export interface TopicArticlesResponse {
  items: any[]; // Article type
  total: number;
  page: number;
  pages: number;
}

export interface TopicSummaryResponse {
  topics: TopicWithCount[];
  total: number;
}

export interface TopicWithCount {
  topic: Topic;
  articles_count: number;
}

export interface TopicTrendingResponse extends TopicListResponse {
  trending_topic_articles?: {[key: string]: any[]};
}

export interface TopicClusterResponse {
  clusters: TopicCluster[];
  topic: Topic;
  total: number;
}

export interface LeaningStats {
  leaning_counts: {[key: string]: number};
  leaning_percentages: {[key: string]: number};
  source_leaning_counts: {[source: string]: {[leaning: string]: number}};
  total_articles: number;
  articles_with_leaning: number;
}

export interface TopicCluster {
  id: number;
  name: string;
  description: string;
  keywords: string[];
  article_count: number;
  score: number;
  articles: any[];
}

export interface TopicSummary {
  id: number;
  name: string;
  newspaper3k_summary?: string;
  flant5_summary?: string;
  flant5_sentiment?: string;
  flant5_bias?: string;
  generated_now?: boolean;
  error?: string;
  status?: 'complete' | 'generating' | 'pending' | 'delayed' | 'unavailable';
  topic_age_minutes?: number;
  topic_type?: 'global' | 'topic_specific';
}

export const topicsService = {
  // Get all topics with pagination
  async getTopics(page: number = 1, limit: number = 20): Promise<TopicListResponse> {
    try {
      const skip = (page - 1) * limit;
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics?skip=${skip}&limit=${limit}`, { headers });
      return response.data;
    } catch (error) {
      console.error('Error fetching topics:', error);
      throw error;
    }
  },

  // Get topic details by ID
  async getTopic(id: number): Promise<Topic> {
    try {
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get<TopicResponse>(`${API_URL}/api/topics/${id}`, { headers });
      
      // Check if the response has the expected format
      if (response.data && response.data.topic) {
        // The API returns a wrapper object with "topic" property and "is_trending_topic" flag
        // Add the trending flag to the topic object for easy access
        const topic = response.data.topic;
        topic.is_trending_topic = response.data.is_trending_topic;
        return topic;
      } else {
        console.error('Unexpected response format from topic API:', response.data);
        throw new Error('Invalid response format from topic API');
      }
    } catch (error: any) {
      console.error(`Error fetching topic ${id}:`, error);
      
      // Check for 404 (topic not found)
      if (error.response && error.response.status === 404) {
        throw new Error(`Topic with ID ${id} not found`);
      }
      
      throw error;
    }
  },

  // Get articles for a specific topic
  async getTopicArticles(topicId: number, page: number = 1, limit: number = 20): Promise<TopicArticlesResponse> {
    try {
      const skip = (page - 1) * limit;
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/${topicId}/articles?skip=${skip}&limit=${limit}`, { headers });
      return response.data;
    } catch (error) {
      console.error(`Error fetching articles for topic ${topicId}:`, error);
      throw error;
    }
  },

  // Search topics by name
  async searchTopics(query: string, page: number = 1, limit: number = 20): Promise<TopicListResponse> {
    try {
      const skip = (page - 1) * limit;
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/search?q=${encodeURIComponent(query)}&skip=${skip}&limit=${limit}`, { headers });
      return response.data;
    } catch (error) {
      console.error('Error searching topics:', error);
      throw error;
    }
  },

  // Get trending topics
  async getTrendingTopics(days: number = 7, limit: number = 10): Promise<TopicTrendingResponse> {
    try {
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/trending?days=${days}&limit=${limit}`, { headers });
      return response.data;
    } catch (error) {
      console.error('Error fetching trending topics:', error);
      throw error;
    }
  },

  // Get trending clusters within a specific topic
  async getTopicTrendingClusters(topicId: number, days: number = 7, limit: number = 5): Promise<TopicClusterResponse> {
    try {
      // Validate the topic ID - prevent calls with invalid IDs
      // Article IDs are usually much higher than topic IDs, so we can use this as a heuristic
      // Also prevent negative IDs which are used for trending topics
      if (!topicId || isNaN(topicId) || topicId < 0 || topicId > 10000) {
        console.log(`Invalid or out-of-range topic ID for trending clusters: ${topicId}. This is likely an article ID being passed incorrectly.`);
        return {
          clusters: [],
          topic: {
            id: topicId || 0,
            name: "Unknown Topic",
            description: null
          },
          total: 0
        };
      }
      
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/${topicId}/trending?days=${days}&limit=${limit}`, { headers });
      return response.data;
    } catch (error: any) {
      console.error(`Error fetching trending clusters for topic ${topicId}:`, error);
      
      // Return empty result instead of throwing for 404s
      if (error.response && error.response.status === 404) {
        return {
          clusters: [],
          topic: {
            id: topicId,
            name: "Unknown Topic",
            description: null
          },
          total: 0
        };
      }
      
      throw error;
    }
  },

  async getTopicLeaningStats(topicId: number): Promise<LeaningStats> {
    try {
      // Validate the topic ID
      if (!topicId || isNaN(topicId) || topicId > 10000) {
        console.log(`Invalid or out-of-range topic ID for leaning stats: ${topicId}`);
        return {
          leaning_counts: {},
          leaning_percentages: {},
          source_leaning_counts: {},
          total_articles: 0,
          articles_with_leaning: 0
        };
      }
      
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/${topicId}/leaning-stats`, { headers });
      return response.data;
    } catch (error: any) {
      console.error(`Error fetching leaning stats for topic ${topicId}:`, error);
      
      // Return empty result instead of throwing for 404s
      if (error.response && error.response.status === 404) {
        return {
          leaning_counts: {},
          leaning_percentages: {},
          source_leaning_counts: {},
          total_articles: 0,
          articles_with_leaning: 0
        };
      }
      
      throw error;
    }
  },

  async getTopicAnalysis(topicId: number): Promise<TopicSummary> {
    try {
      // Validate the topic ID
      if (!topicId || isNaN(topicId)) {
        console.log(`Invalid topic ID for summary: ${topicId}`);
        throw new Error("Invalid topic ID");
      }
      
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/${topicId}/summarize`, { headers });
      return response.data;
    } catch (error: any) {
      console.error(`Error fetching summary for topic ${topicId}:`, error);
      
      // Re-throw for proper error handling
      throw error;
    }
  },

  // Get topic summary (topics with article counts)
  async getTopicSummary(minArticles: number = 1): Promise<TopicSummaryResponse> {
    try {
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/summary?min_articles=${minArticles}`, { headers });
      return response.data;
    } catch (error) {
      console.error('Error fetching topic summary:', error);
      throw error;
    }
  },

  // Debug endpoint - List topics with summaries available
  async getTopicsWithSummaries(): Promise<{total: number, topics: any[]}> {
    try {
      const token = authService.getToken();
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await axios.get(`${API_URL}/api/topics/debug/summaries`, { headers });
      return response.data;
    } catch (error) {
      console.error('Error fetching topics with summaries:', error);
      throw error;
    }
  }
}; 