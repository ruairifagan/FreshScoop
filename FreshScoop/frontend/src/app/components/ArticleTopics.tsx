'use client';

import React from 'react';
import Link from 'next/link';

interface Topic {
  id: number;
  name: string;
  description?: string;
  category?: string;
  is_trending?: boolean;
}

interface ArticleTopicsProps {
  regularTopics?: Topic[];
  trendingTopics?: Topic[];
}

const ArticleTopics: React.FC<ArticleTopicsProps> = ({ regularTopics = [], trendingTopics = [] }) => {
  if (regularTopics.length === 0 && trendingTopics.length === 0) {
    return null;
  }

  return (
    <div className="space-y-3">
      {/* Regular Topics */}
      {regularTopics.length > 0 && (
        <div>
          <span className="font-semibold block text-sm text-gray-500">Topics</span>
          <div className="flex flex-wrap gap-1 mt-1">
            {regularTopics.map((topic) => (
              <Link 
                href={`/topics/${topic.id}`}
                key={topic.id}
                className="inline-block bg-blue-100 text-blue-900 px-2 py-1 rounded-full text-xs hover:bg-blue-200"
              >
                {topic.name}
              </Link>
            ))}
          </div>
        </div>
      )}
      
      {/* Trending Topics */}
      {trendingTopics.length > 0 && (
        <div>
          <span className="font-semibold block text-sm text-gray-500 mt-2">Trending Topics</span>
          <div className="flex flex-wrap gap-1 mt-1">
            {trendingTopics.map((topic) => (
              <Link 
                href={`/topics/${topic.id}`}
                key={topic.id}
                className="inline-block bg-purple-100 text-purple-900 px-2 py-1 rounded-full text-xs hover:bg-purple-200"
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

export default ArticleTopics; 