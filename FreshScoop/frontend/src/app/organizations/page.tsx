'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import Image from 'next/image';
import { authService } from '@/services/auth';
import { apiService, Organization, getOrganizationLogoUrl } from '@/services/api';
import { countries, continents, getContinentNameByCode, getCountryByName } from '@/constants/countries';

export default function OrganizationsPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [error, setError] = useState('');
  const [selectedRegion, setSelectedRegion] = useState<string>('');
  const [selectedContinent, setSelectedContinent] = useState<string>('');
  const [availableRegions, setAvailableRegions] = useState<string[]>([]);
  const [allOrganizations, setAllOrganizations] = useState<Organization[]>([]);

  useEffect(() => {
    async function checkAuthAndLoadData() {
      // Check if user is authenticated
      if (!authService.isAuthenticated()) {
        console.log("User is not authenticated. Redirecting to login page.");
        router.push('/');
        return;
      }

      try {
        // Fetch current user to validate token
        const currentUser = await authService.fetchCurrentUser();
        
        if (!currentUser) {
          console.error("Failed to fetch current user. Token may be invalid.");
          authService.logout();
          router.push('/');
          return;
        }

        // Load all organizations first
        try {
          setLoading(true);
          
          // Get all organizations
          const orgsData = await apiService.getOrganizations();
          setAllOrganizations(orgsData || []);
          
          // Apply filters
          filterOrganizations(orgsData, selectedContinent, selectedRegion);
          
        } catch (error) {
          console.error('Failed to load organizations:', error);
          setError('Failed to load organizations. Please try again later.');
        } finally {
          setLoading(false);
        }
      } catch (error) {
        console.error("Error during authentication check:", error);
        authService.logout();
        router.push('/');
      }
    }

    checkAuthAndLoadData();
  }, [router]);

  // Function to filter organizations based on selected continent and region
  const filterOrganizations = (orgs: Organization[], continent: string, region: string) => {
    let filteredOrgs = [...orgs];
    
    // Filter by region (country) if selected
    if (region) {
      filteredOrgs = filteredOrgs.filter(org => org.region === region);
    }
    // Filter by continent if selected and no specific region
    else if (continent) {
      filteredOrgs = filteredOrgs.filter(org => {
        if (!org.region) return false;
        const country = getCountryByName(org.region);
        return country?.continent === continent;
      });
    }
    
    setOrganizations(filteredOrgs);
    
    // Extract available regions for the filter dropdown
    const regions = orgs
      .map(org => org.region)
      .filter((region): region is string => !!region)
      .filter((region, index, self) => self.indexOf(region) === index)
      .sort();
    setAvailableRegions(regions);
  };

  // Apply filters when selections change
  useEffect(() => {
    if (allOrganizations.length > 0) {
      filterOrganizations(allOrganizations, selectedContinent, selectedRegion);
    }
  }, [selectedContinent, selectedRegion, allOrganizations]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="flex items-center space-x-2">
          <svg className="animate-spin h-5 w-5 text-blue-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <p className="text-blue-600 font-medium">Loading organizations...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto">
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-900">Organizations</h1>
            <p className="text-gray-600 mt-1">Browse all feed providers in the system</p>
          </div>
          <div className="flex items-center space-x-3">
            <button
              onClick={() => router.push('/dashboard')}
              className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Back to Dashboard
            </button>
            {authService.getCurrentUser()?.is_admin && (
              <button
                onClick={() => router.push('/rssadder')}
                className="px-4 py-2 bg-blue-600 border border-transparent rounded-md shadow-sm text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
              >
                Add New Organization
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg">
            {error}
          </div>
        )}
        
        {/* Filter controls */}
        <div className="mb-6 bg-white p-4 rounded-lg shadow">
          <h2 className="text-lg font-medium text-gray-900 mb-3">Filter Organizations</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label htmlFor="continent-filter" className="block text-sm font-medium text-gray-700 mb-1">
                Filter by Continent
              </label>
              <select
                id="continent-filter"
                value={selectedContinent}
                onChange={(e) => {
                  setSelectedContinent(e.target.value);
                  setSelectedRegion(''); // Reset region when continent changes
                }}
                className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
              >
                <option value="">All Continents</option>
                {continents.map((continent) => (
                  <option key={continent.code} value={continent.code}>
                    {continent.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="region-filter" className="block text-sm font-medium text-gray-700 mb-1">
                Filter by Country
              </label>
              <select
                id="region-filter"
                value={selectedRegion}
                onChange={(e) => {
                  const regionValue = e.target.value;
                  setSelectedRegion(regionValue);
                  
                  // If a country is selected, set the continent based on the country
                  if (regionValue) {
                    const country = getCountryByName(regionValue);
                    if (country) {
                      setSelectedContinent(country.continent);
                    }
                  }
                }}
                className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
              >
                <option value="">All Countries</option>
                {countries
                  .filter(country => !selectedContinent || country.continent === selectedContinent)
                  .map((country) => (
                    <option key={country.code} value={country.name}>
                      {country.name}
                    </option>
                  ))}
              </select>
            </div>
          </div>
          {(selectedRegion || selectedContinent) && (
            <div className="mt-3 flex justify-end">
              <button
                onClick={() => {
                  setSelectedRegion('');
                  setSelectedContinent('');
                }}
                className="text-sm text-blue-600 hover:text-blue-800 flex items-center"
              >
                <svg className="h-4 w-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
                Clear Filters
              </button>
            </div>
          )}
        </div>

        {organizations.length === 0 && !error ? (
          <div className="bg-white p-8 rounded-xl shadow-md text-center">
            <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
            </svg>
            <h3 className="mt-2 text-lg font-medium text-gray-900">No organizations found</h3>
            <p className="mt-1 text-gray-500">Start by adding an organization to the system.</p>
            {authService.getCurrentUser()?.is_admin && (
              <button
                onClick={() => router.push('/rssadder')}
                className="mt-4 px-4 py-2 bg-blue-600 border border-transparent rounded-md shadow-sm text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
              >
                Add Organization
              </button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {organizations.map((org) => (
              <Link 
                key={org.id} 
                href={`/organizations/${org.id}`}
                className="bg-white overflow-hidden rounded-xl shadow-md hover:shadow-lg transition-shadow duration-300 p-5"
              >
                <div className="flex items-start">
                  {/* Logo in a squircle */}
                  <div className="h-16 w-16 rounded-xl overflow-hidden bg-white border border-gray-200 shadow-sm flex-shrink-0 mr-4">
                    {org.id ? (
                      <div className="relative h-full w-full">
                        <Image 
                          src={getOrganizationLogoUrl(org.id)} 
                          alt={org.name} 
                          fill
                          className="object-contain"
                          priority
                          unoptimized={true}
                          onError={(e) => {
                            console.error(`Error loading organization logo for ${org.name}`);
                            const target = e.target as HTMLImageElement;
                            target.onerror = null;
                            target.src = `https://via.placeholder.com/100?text=${encodeURIComponent(org.name.charAt(0).toUpperCase())}`;
                          }}
                        />
                      </div>
                    ) : (
                      <div className="h-full w-full flex items-center justify-center bg-blue-100">
                        <span className="text-2xl font-bold text-blue-600">
                          {org.name.charAt(0).toUpperCase()}
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Organization name */}
                  <div className="flex-1">
                    <h3 className="text-lg font-semibold text-gray-900 truncate">{org.name}</h3>
                    <span className="inline-flex h-6 items-center rounded-full bg-blue-100 px-2.5 py-0.5 text-xs font-medium text-blue-800 mt-1">
                      Organization
                    </span>
                    {org.region && (
                      <span className="ml-2 inline-flex h-6 items-center rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-medium text-green-800">
                        {org.region}
                      </span>
                    )}
                  </div>
                </div>

                {/* Organization details */}
                <div className="mt-4">
                  <p className="text-sm text-gray-500 mb-4 line-clamp-2">
                    {org.description || 'No description available'}
                  </p>
                  <div className="flex justify-end">
                    <span className="text-sm text-blue-600 flex items-center">
                      View details
                      <svg className="h-4 w-4 ml-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
                      </svg>
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
} 