import React, { FC } from 'react';

interface LeaningStats {
  leaning_counts: {[key: string]: number};
  leaning_percentages: {[key: string]: number};
  source_leaning_counts: {[source: string]: {[leaning: string]: number}};
  total_articles: number;
  articles_with_leaning: number;
}

interface LeaningStatsProps {
  stats: LeaningStats;
}

// Define the types of valid leanings
type LeaningType = 'left' | 'mid left' | 'center' | 'mid right' | 'right' | 'unknown';

// Define colors for each leaning category
const leaningColors: Record<LeaningType, string> = {
  'left': 'bg-blue-600',
  'mid left': 'bg-blue-400',
  'center': 'bg-gray-400',
  'mid right': 'bg-red-400',
  'right': 'bg-red-600',
  'unknown': 'bg-gray-300',
};

// Display names for each leaning category
const leaningDisplayNames: Record<LeaningType, string> = {
  'left': 'Left',
  'mid left': 'Mid Left',
  'center': 'Center',
  'mid right': 'Mid Right',
  'right': 'Right',
  'unknown': 'Unknown',
};

const LeaningStats: FC<LeaningStatsProps> = ({ stats }) => {
  if (!stats || !stats.leaning_percentages || Object.keys(stats.leaning_percentages).length === 0) {
    return null;
  }

  // Sort the leanings in a logical order
  const leaningOrder: LeaningType[] = ['left', 'mid left', 'center', 'mid right', 'right'];
  
  // Get sources sorted by article count
  const sortedSources = Object.entries(stats.source_leaning_counts)
    .map(([source, leanings]) => ({
      name: source,
      count: Object.values(leanings).reduce((sum, count) => sum + count, 0),
      leanings
    }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 5); // Only show top 5 sources
  
  return (
    <div className="bg-white rounded-lg shadow-md p-4 mb-6">
      <h2 className="text-lg font-bold mb-3 text-gray-900">Political Leaning Analysis</h2>
      
      {/* Percentage breakdown visualization */}
      <div className="mb-4">
        <h3 className="text-sm font-semibold text-gray-800 mb-2">Coverage by Political Leaning</h3>
        <div className="flex h-5 rounded-full overflow-hidden">
          {leaningOrder.map(leaning => {
            const percentage = stats.leaning_percentages[leaning] || 0;
            if (percentage === 0) return null;
            return (
              <div 
                key={leaning}
                className={`${leaningColors[leaning as LeaningType]} relative`}
                style={{ width: `${percentage}%` }}
                title={`${leaningDisplayNames[leaning as LeaningType]}: ${percentage}%`}
              >
                {percentage >= 10 && (
                  <span className="absolute inset-0 flex items-center justify-center text-xs text-white font-bold">
                    {percentage}%
                  </span>
                )}
              </div>
            );
          })}
        </div>
        <div className="flex text-xs mt-1 justify-between">
          <span className="text-blue-600 font-medium">Left</span>
          <span className="text-gray-500 font-medium">Center</span>
          <span className="text-red-600 font-medium">Right</span>
        </div>
      </div>
      
      {/* Source breakdown */}
      {sortedSources.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-gray-900 mb-2">Top Sources by Leaning</h3>
          <div className="space-y-2">
            {sortedSources.map(source => (
              <div key={source.name} className="text-sm">
                <div className="flex justify-between mb-1">
                  <span className="font-medium truncate text-gray-800" title={source.name}>
                    {source.name} ({source.count})
                  </span>
                </div>
                <div className="flex h-3 rounded-full overflow-hidden">
                  {leaningOrder.map(leaning => {
                    const count = source.leanings[leaning] || 0;
                    const percentage = count / source.count * 100;
                    if (percentage === 0) return null;
                    return (
                      <div 
                        key={leaning}
                        className={`${leaningColors[leaning as LeaningType]}`}
                        style={{ width: `${percentage}%` }}
                        title={`${leaningDisplayNames[leaning as LeaningType]}: ${count} articles (${Math.round(percentage)}%)`}
                      />
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
      
      <div className="mt-3 text-xs text-gray-500">
        Based on {stats.articles_with_leaning} articles with detected political leaning
      </div>
    </div>
  );
};

export default LeaningStats; 