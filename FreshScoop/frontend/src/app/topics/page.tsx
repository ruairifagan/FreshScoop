'use client';

import { useState, useEffect } from 'react';
import { topicsService, Topic, TopicWithCount } from '@/services/topics';
import Link from 'next/link';

export default function TopicsPage() {
  const [generalTopics, setGeneralTopics] = useState<TopicWithCount[]>([]);
  const [trendingTopics, setTrendingTopics] = useState<Topic[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchTopics = async () => {
      setIsLoading(true);
      setError(null);
      
      try {
        // Fetch general topics with article counts
        const summaryResponse = await topicsService.getTopicSummary(5); // Topics with at least 5 articles
        setGeneralTopics(summaryResponse.topics);
        
        // Fetch trending topics - using a tighter time window (3 days) to find current trends
        const trendingResponse = await topicsService.getTrendingTopics(3, 6); // Last 3 days, 6 topics
        setTrendingTopics(trendingResponse.items);
      } catch (err) {
        console.error('Error fetching topics:', err);
        setError('Failed to load topics. Please try again later.');
      } finally {
        setIsLoading(false);
      }
    };
    
    fetchTopics();
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <h1 className="text-3xl font-bold text-gray-900 mb-8">Topics</h1>
      
      {isLoading ? (
        <div className="flex justify-center items-center h-48">
          <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
        </div>
      ) : error ? (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded relative">
          {error}
        </div>
      ) : (
        <>
          {/* Trending Topics Section */}
          {trendingTopics.length > 0 && (
            <section className="mb-12">
              <h2 className="text-2xl font-bold text-gray-900 mb-4">Trending Topics</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {trendingTopics.map((topic: Topic) => (
                  <Link
                    key={topic.id}
                    href={`/topics/${topic.id}`}
                    className="bg-gradient-to-br from-blue-500 to-indigo-600 text-white rounded-lg p-6 shadow-md hover:shadow-lg transition-shadow duration-200"
                  >
                    <h3 className="text-xl font-semibold mb-2">{topic.name}</h3>
                    {topic.description && (
                      <p className="text-white mb-2">
                        {topic.description.length > 100
                          ? `${topic.description.substring(0, 100)}...`
                          : topic.description}
                      </p>
                    )}
                  </Link>
                ))}
              </div>
            </section>
          )}
          
          {/* General Topics Section */}
          <section>
            <h2 className="text-2xl font-bold text-gray-900 mb-4">General Topics</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {generalTopics.map(({ topic, articles_count }: TopicWithCount) => (
                <Link
                  key={topic.id}
                  href={`/topics/${topic.id}`}
                  className="bg-white border border-gray-200 rounded-lg p-6 shadow-sm hover:shadow-md transition-shadow duration-200"
                >
                  <h3 className="text-xl font-semibold text-gray-900 mb-2">{topic.name}</h3>
                  {topic.description && (
                    <p className="text-gray-800 mb-4">
                      {topic.description.length > 120
                        ? `${topic.description.substring(0, 120)}...`
                        : topic.description}
                    </p>
                  )}
                  <div className="text-sm text-blue-600 font-medium">
                    {articles_count} {articles_count === 1 ? 'article' : 'articles'}
                  </div>
                </Link>
              ))}
              
              {generalTopics.length === 0 && (
                <div className="col-span-full text-gray-500 text-center py-8">
                  No topics found. Please check back later.
                </div>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
} 