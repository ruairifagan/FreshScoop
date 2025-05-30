'use client';

import React from 'react';
import Link from 'next/link';

interface Topic {
  id: number;
  name: string;
  description?: string | null;
  category?: string;
  is_trending?: boolean;
}

interface RelatedTopicsProps {
  topics?: Topic[] | null;
  trendingTopics?: Topic[] | null;
  className?: string;
}

/**
 * A component for displaying topics related to an article.
 * This component does NOT make any API calls - it only displays data passed to it.
 */
const RelatedTopics: React.FC<RelatedTopicsProps> = ({ 
  topics = [], 
  trendingTopics = [],
  className = "" 
}) => {
  const regularTopics = topics || [];
  const trending = trendingTopics || [];
  
  if (regularTopics.length === 0 && trending.length === 0) {
    return null;
  }

  return (
    <div className={`space-y-3 ${className}`}>
      {/* Regular Topics */}
      {regularTopics.length > 0 && (
        <div>
          <span className="font-semibold block text-sm text-gray-500">Topics</span>
          <div className="flex flex-wrap gap-1 mt-1">
            {regularTopics.map((topic) => (
              <Link 
                href={`/topics/${topic.id}`}
                key={topic.id}
                className="inline-block bg-blue-100 text-blue-800 px-2 py-1 rounded-full text-xs hover:bg-blue-200"
              >
                {topic.name}
              </Link>
            ))}
          </div>
        </div>
      )}
      
      {/* Trending Topics */}
      {trending.length > 0 && (
        <div>
          <span className="font-semibold block text-sm text-gray-500 mt-2">Trending Topics</span>
          <div className="flex flex-wrap gap-1 mt-1">
            {trending.map((topic) => (
              <Link 
                href={`/topics/${topic.id}`}
                key={topic.id}
                className="inline-block bg-purple-100 text-purple-800 px-2 py-1 rounded-full text-xs hover:bg-purple-200"
              >
                {topic.name}
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default RelatedTopics; 