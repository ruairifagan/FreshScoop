'use client';

import React, { useEffect, useState } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { formatDistanceToNow } from 'date-fns';
import { Article, Feed, apiService, getOrganizationLogoUrl } from '@/services/api';

interface ArticleCardProps {
  article: Article;
}

const ArticleCard: React.FC<ArticleCardProps> = ({ article }) => {
  const {
    id,
    title,
    description,
    published_at,
    image_url,
    feed_id
  } = article;

  const [feed, setFeed] = useState<Feed | null>(null);

  // Fetch the feed info when component mounts
  useEffect(() => {
    // Function to get the feed
    async function getFeed() {
      try {
        const feedData = await apiService.getFeed(feed_id);
        setFeed(feedData);
      } catch (error) {
        console.error("Couldn't load feed:", error);
      }
    }
    
    getFeed();
  }, [feed_id]);

  // Format the date for display
  let formattedDate = 'Unknown date';
  if (published_at) {
    formattedDate = formatDistanceToNow(new Date(published_at), { addSuffix: true });
  }

  // Use placeholder if no image is provided
  const imageUrl = image_url || '/images/placeholder-image.jpg';

  // Get organization details from feed
  const orgName = feed?.organization?.name || feed?.title || 'Unknown Source';
  const hasOrgLogo = Boolean(feed?.organization?.id);
  
  // Parse categories
  let category = null;
  if (article.categories) {
    try {
      const categories = JSON.parse(article.categories);
      if (categories && categories.length > 0) {
        category = categories[0].name;
      }
    } catch (e) {
      // Invalid JSON format
    }
  }

  return (
    <Link href={`/articles/${id}`} className="block">
      <div className="bg-white dark:bg-gray-800 rounded-lg shadow-md hover:shadow-lg transition-shadow duration-300 overflow-hidden flex flex-col h-full">
        <div className="p-4 flex items-start">
          {/* Article image */}
          <div className="flex-shrink-0 mr-4 relative w-24 h-24 rounded-xl overflow-hidden border border-gray-200">
            <Image
              src={imageUrl}
              alt={title}
              fill
              className="object-cover"
              onError={(e) => {
                e.currentTarget.src = '/images/placeholder-image.jpg';
              }}
            />
          </div>
          
          {/* Article content */}
          <div className="flex-grow relative">
            {/* Organization logo */}
            {hasOrgLogo && feed && feed.organization && (
              <div className="absolute top-0 right-0 rounded-full overflow-hidden w-8 h-8 bg-white shadow-sm border border-gray-100">
                <Image
                  src={getOrganizationLogoUrl(feed.organization.id)}
                  alt={orgName}
                  fill
                  className="object-cover p-1"
                />
              </div>
            )}
            
            {/* Title */}
            <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-2 line-clamp-2 pr-10">
              {title}
            </h3>
            
            {/* Description */}
            {description && (
              <p className="text-gray-600 dark:text-gray-300 text-sm mb-4 line-clamp-2">
                {description}
              </p>
            )}
            
            {/* Footer with source and date */}
            <div className="flex items-center justify-between text-xs mt-auto">
              <span className="text-blue-600 font-medium">{orgName}</span>
              <span className="text-gray-500 dark:text-gray-400">{formattedDate}</span>
            </div>

            {/* Category tag */}
            {category && (
              <div className="mt-2">
                <span className="inline-block text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200 px-2 py-1 rounded-full">
                  {category}
                </span>
              </div>
            )}
          </div>
        </div>
      </div>
    </Link>
  );
};

export default ArticleCard; 