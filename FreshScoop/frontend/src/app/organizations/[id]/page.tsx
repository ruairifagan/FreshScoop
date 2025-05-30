'use client';

import { useEffect, useState } from 'react';
import { useRouter, useParams } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import { authService } from '@/services/auth';
import { apiService, Organization, Feed, getOrganizationLogoUrl } from '@/services/api';
import { countries, continents, getContinentNameByCode, getCountriesByContinent, getCountryByName } from '@/constants/countries';
import rssValidator from '@/services/rssValidator';

export default function OrganizationDetailPage() {
  const router = useRouter();
  const params = useParams();
  const [loading, setLoading] = useState(true);
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [feeds, setFeeds] = useState<Feed[]>([]);
  const [error, setError] = useState('');
  
  // Modal states
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [showEditFeedModal, setShowEditFeedModal] = useState(false);
  const [showAddFeedModal, setShowAddFeedModal] = useState(false);
  const [showEditOrgModal, setShowEditOrgModal] = useState(false);
  const [showDeleteOrgModal, setShowDeleteOrgModal] = useState(false);
  
  // Debug for modal
  useEffect(() => {
    console.log("Edit Org Modal state:", showEditOrgModal);
  }, [showEditOrgModal]);
  
  // Selected feed for editing or deleting
  const [selectedFeed, setSelectedFeed] = useState<Feed | null>(null);
  
  // Form states
  const [feedForm, setFeedForm] = useState({ title: '', url: '', description: '' });
  const [formState, setFormState] = useState<{
    name: string;
    logo_file: File | null;
    isSubmitting: boolean;
  }>({
    name: '',
    logo_file: null,
    isSubmitting: false,
  });
  
  // Status messages
  const [deleteStatus, setDeleteStatus] = useState<{ success: boolean; message: string } | null>(null);
  const [formError, setFormError] = useState('');
  const [validatingRss, setValidatingRss] = useState(false);

  // Organization form with more properties
  const [organizationForm, setOrganizationForm] = useState<{
    name: string;
    description: string;
    website: string;
    region: string;
    continent: string;
    logo_file: File | null;
    logo_preview: string;
  }>({
    name: '',
    description: '',
    website: '',
    region: '',
    continent: '',
    logo_file: null,
    logo_preview: ''
  });

  const [userFollowedFeeds, setUserFollowedFeeds] = useState<number[]>([]);

  // Handle organization edit form changes
  const handleEditOrgFormChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { name, value } = e.target;
    setOrganizationForm((prevState) => ({
      ...prevState,
      [name]: value
    }));
  };
  
  // Handle logo file selection
  const handleLogoChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    if (event.target && event.target.files) {
      const file = event.target.files[0] || null;
      if (file) {
        const previewUrl = URL.createObjectURL(file);
        setOrganizationForm({
          ...organizationForm,
          logo_file: file,
          logo_preview: previewUrl
        });
      }
    }
  };
  
  // Handle organization update
  const handleUpdateOrganization = async () => {
    if (!organization) return;
    
    try {
      setFormState(prev => ({ ...prev, isSubmitting: true }));
      setFormError('');
      
      if (!organizationForm.name.trim()) {
        setFormError('Organization name is required');
        setFormState(prev => ({ ...prev, isSubmitting: false }));
        return;
      }
      
      console.log('Updating organization with data:', organizationForm);
      
      if (organizationForm.logo_file) {
        const formData = new FormData();
        formData.append('name', organizationForm.name);
        
        // Only append description if it exists
        if (organizationForm.description !== undefined) {
          formData.append('description', organizationForm.description);
        }
        
        // Only append website if it exists
        if (organizationForm.website !== undefined) {
          formData.append('website', organizationForm.website);
        }
        
        // Only append region if it exists
        if (organizationForm.region !== undefined) {
          formData.append('region', organizationForm.region);
        }
        
        formData.append('logo', organizationForm.logo_file);
        
        await apiService.updateOrganizationWithLogo(organization.id, formData);
      } else {
        // Create an object with only the fields that are defined
        const updateData: {
          name: string;
          description?: string;
          website?: string;
          region?: string;
        } = {
          name: organizationForm.name,
        };
        
        // Only include description if it exists
        if (organizationForm.description !== undefined) {
          updateData.description = organizationForm.description;
        }
        
        // Only include website if it exists
        if (organizationForm.website !== undefined) {
          updateData.website = organizationForm.website;
        }
        
        // Only include region if it exists
        if (organizationForm.region !== undefined) {
          updateData.region = organizationForm.region;
        }
        
        await apiService.updateOrganization(organization.id, updateData);
      }
      
      setShowEditOrgModal(false);
      await refreshData();
      
    } catch (error) {
      console.error('Error updating organization:', error);
      setFormError(`Failed to update organization: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setFormState(prev => ({ ...prev, isSubmitting: false }));
    }
  };

  // Handle feed form changes
  const handleFeedFormChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { name, value } = e.target;
    setFeedForm(prev => ({ ...prev, [name]: value }));
  };
  
  // Open edit feed modal
  const handleEditFeedClick = (feed: Feed) => {
    setSelectedFeed(feed);
    setFeedForm({
      title: feed.title,
      url: feed.url,
      description: feed.description || ''
    });
    setShowEditFeedModal(true);
  };
  
  // Open add feed modal
  const handleAddFeedClick = () => {
    setFeedForm({ title: '', url: '', description: '' });
    setShowAddFeedModal(true);
  };
  
  // Open delete feed modal
  const handleDeleteFeedClick = (feed: Feed) => {
    setSelectedFeed(feed);
    setShowDeleteModal(true);
  };
  
  // Handle feed update
  const handleUpdateFeed = async () => {
    if (!selectedFeed || !organization) return;
    
    try {
      setFormState(prev => ({ ...prev, isSubmitting: true }));
      setFormError('');
      
      // Validate form
      if (!feedForm.title.trim()) {
        setFormError('Feed title is required');
        setFormState(prev => ({ ...prev, isSubmitting: false }));
        return;
      }
      
      // Check if title has changed and validate for duplicates
      if (feedForm.title !== selectedFeed.title) {
        try {
          console.log('Feed title changed, checking for duplicates');
          const titleExists = await apiService.checkFeedTitleExists(feedForm.title, organization.id);
          if (titleExists) {
            setFormError(`A feed with the name "${feedForm.title}" already exists for this organization`);
            setFormState(prev => ({ ...prev, isSubmitting: false }));
            return;
          }
        } catch (error) {
          console.error('Error checking feed title:', error);
          setFormError('Could not verify if feed title already exists');
          setFormState(prev => ({ ...prev, isSubmitting: false }));
          return;
        }
      }
      
      // Validate RSS feed only if URL has changed
      if (feedForm.url !== selectedFeed.url) {
        setValidatingRss(true);
        const isValid = await validateRssFeed(feedForm.url);
        setValidatingRss(false);
        if (!isValid) {
          setFormState(prev => ({ ...prev, isSubmitting: false }));
          return;
        }
        
        // Check if feed URL already exists in another feed
        try {
          const exists = await apiService.checkFeedUrlExists(feedForm.url);
          if (exists) {
            setFormError('This RSS feed URL already exists in the database');
            setFormState(prev => ({ ...prev, isSubmitting: false }));
            return;
          }
        } catch (error) {
          setFormError('Could not verify if feed URL already exists');
          setFormState(prev => ({ ...prev, isSubmitting: false }));
          return;
        }
      }
      
      // Update feed with proper data structure
      const updateData = {
        title: feedForm.title,
        url: feedForm.url,
        description: feedForm.description,
        organization_id: organization.id
      };
      
      console.log('Updating feed with data:', updateData);
      const updatedFeed = await apiService.updateFeed(selectedFeed.id, updateData);
      
      // Update feeds list
      setFeeds(prev => prev.map(feed => feed.id === updatedFeed.id ? updatedFeed : feed));
      setShowEditFeedModal(false);
    } catch (error) {
      console.error('Error updating feed:', error);
      setFormError(`Failed to update feed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setFormState(prev => ({ ...prev, isSubmitting: false }));
    }
  };
  
  // Handle feed creation
  const handleAddFeed = async () => {
    if (!organization) return;
    
    try {
      setFormState(prev => ({ ...prev, isSubmitting: true }));
      setFormError('');
      
      // Validate form
      if (!feedForm.title.trim()) {
        setFormError('Feed title is required');
        setFormState(prev => ({ ...prev, isSubmitting: false }));
        return;
      }
      
      // Check if feed title already exists for this organization
      try {
        console.log('Checking if feed title already exists for this organization');
        const titleExists = await apiService.checkFeedTitleExists(feedForm.title, organization.id);
        if (titleExists) {
          setFormError(`A feed with the name "${feedForm.title}" already exists for this organization`);
          setFormState(prev => ({ ...prev, isSubmitting: false }));
          return;
        }
      } catch (error) {
        console.error('Error checking feed title:', error);
        setFormError('Could not verify if feed title already exists');
        setFormState(prev => ({ ...prev, isSubmitting: false }));
        return;
      }
      
      // Validate RSS feed
      const isValid = await validateRssFeed(feedForm.url);
      if (!isValid) {
        setFormState(prev => ({ ...prev, isSubmitting: false }));
        return;
      }
      
      // Check if feed URL already exists
      try {
        const exists = await apiService.checkFeedUrlExists(feedForm.url);
        if (exists) {
          setFormError('This RSS feed URL already exists in the database');
          setFormState(prev => ({ ...prev, isSubmitting: false }));
          return;
        }
      } catch (error) {
        setFormError('Could not verify if feed URL already exists');
        setFormState(prev => ({ ...prev, isSubmitting: false }));
        return;
      }
      
      // Create feed
      const newFeed = await apiService.createFeed({
        title: feedForm.title,
        url: feedForm.url,
        description: feedForm.description,
        organization_type: 'existing',
        organization_id: organization.id
      });
      
      // Update feeds list
      setFeeds(prev => [...prev, newFeed]);
      setShowAddFeedModal(false);
    } catch (error) {
      console.error('Error adding feed:', error);
      setFormError(`Failed to add feed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setFormState(prev => ({ ...prev, isSubmitting: false }));
    }
  };
  
  // Handle feed deletion
  const handleDeleteFeed = async () => {
    if (!selectedFeed) return;
    
    try {
      setFormState(prev => ({ ...prev, isSubmitting: true }));
      
      // Delete feed
      await apiService.deleteFeed(selectedFeed.id);
      
      // Update feeds list
      setFeeds(prev => prev.filter(feed => feed.id !== selectedFeed.id));
      
      // Show success message
      setDeleteStatus({
        success: true,
        message: `Feed "${selectedFeed.title}" was successfully deleted.`
      });
    } catch (error) {
      console.error('Error deleting feed:', error);
      setDeleteStatus({
        success: false,
        message: `Failed to delete feed: ${error instanceof Error ? error.message : String(error)}`
      });
    } finally {
      setFormState(prev => ({ ...prev, isSubmitting: false }));
    }
  };
  
  const closeDeleteModal = () => {
    setShowDeleteModal(false);
    setTimeout(() => setDeleteStatus(null), 300);
  };

  // Validate RSS feed URL
  const validateRssFeed = async (url: string): Promise<boolean> => {
    try {
      setValidatingRss(true);
      setFormError('');
      
      // Call the backend RSS validator using rssValidator service
      const result = await rssValidator.validateRssFeed(url);
      
      // Use type checking to safely access properties
      if ('valid' in result && result.valid) {
        return true;
      } else if ('is_valid' in result && result.is_valid) {
        return true;
      } else {
        // Get message from either format using proper type checking
        let errorMessage = 'The URL does not appear to be a valid RSS feed';
        
        if ('message' in result && result.message) {
          errorMessage = result.message;
        } else if ('error' in result && result.error && typeof result.error === 'string') {
          errorMessage = result.error;
        }
          
        setFormError(`RSS feed validation failed: ${errorMessage}`);
        return false;
      }
    } catch (error) {
      setFormError(`Error validating feed: ${error instanceof Error ? error.message : String(error)}`);
      return false;
    } finally {
      setValidatingRss(false);
    }
  };

  // Fix the refreshData function to use the ID from the route param
  const refreshData = async () => {
    if (params.id) {
      try {
        const refreshedOrganization = await apiService.getOrganization(Number(params.id));
        setOrganization(refreshedOrganization);
      } catch (error) {
        console.error('Error refreshing organization data:', error);
      }
    }
  };

  // Handle organization deletion
  const handleDeleteOrganization = async () => {
    if (!organization) return;
    
    try {
      setFormState(prev => ({ ...prev, isSubmitting: true }));
      
      // Delete organization
      await apiService.deleteOrganization(organization.id);
      
      // Redirect to organizations list
      router.push('/organizations');
      
    } catch (error) {
      console.error('Error deleting organization:', error);
      setFormError(`Failed to delete organization: ${error instanceof Error ? error.message : String(error)}`);
      setFormState(prev => ({ ...prev, isSubmitting: false }));
    }
  };

  // Add a function to toggle user feed subscription
  const handleToggleFollowFeed = async (feedId: number) => {
    try {
      if (userFollowedFeeds.includes(feedId)) {
        // Unfollow feed
        await apiService.unfollowFeed(feedId);
        setUserFollowedFeeds(prev => prev.filter(id => id !== feedId));
      } else {
        // Follow feed
        await apiService.followFeed(feedId);
        setUserFollowedFeeds(prev => [...prev, feedId]);
      }
    } catch (error) {
      console.error('Error toggling feed follow status:', error);
    }
  };

  // Add a function to toggle feed active state
  const handleToggleFeedActive = async (feedId: number, currentActiveState: boolean) => {
    try {
      setFormState(prev => ({ ...prev, isSubmitting: true }));
      
      // Update the feed's active state
      const updatedFeed = await apiService.toggleFeedActiveState(feedId, !currentActiveState);
      
      // Update the feeds list with the updated feed
      setFeeds(prev => prev.map(feed => feed.id === feedId ? updatedFeed : feed));
      
      // Show success message - use a state-based approach instead of direct toast calls
      setDeleteStatus({
        success: true,
        message: `Feed ${!currentActiveState ? 'activated' : 'deactivated'} successfully`
      });
      
      // Hide the message after 3 seconds
      setTimeout(() => {
        setDeleteStatus(null);
      }, 3000);
    } catch (error) {
      console.error('Error toggling feed active state:', error);
      
      // Show error message
      setDeleteStatus({
        success: false,
        message: `Failed to ${!currentActiveState ? 'activate' : 'deactivate'} feed`
      });
      
      // Hide the message after 3 seconds
      setTimeout(() => {
        setDeleteStatus(null);
      }, 3000);
    } finally {
      setFormState(prev => ({ ...prev, isSubmitting: false }));
    }
  };

  useEffect(() => {
    async function checkAuthAndLoadData() {
      // Check if user is authenticated
      if (!authService.isAuthenticated()) {
        console.log("User is not authenticated. Redirecting to login page.");
        router.push('/');
        return;
      }

      try {
        // Log token information for debugging
        const token = authService.getToken();
        console.log("Current token:", token ? `${token.substring(0, 10)}...` : 'No token found');
        
        // Try to refresh the token if needed
        if (token) {
          try {
            const refreshed = await authService.refreshSession();
            console.log("Token refresh attempt result:", refreshed ? "Success" : "Failed");
          } catch (refreshError) {
            console.error("Error refreshing token:", refreshError);
          }
        }
        
        // Fetch current user to validate token
        const currentUser = await authService.fetchCurrentUser();
        
        if (!currentUser) {
          console.error("Failed to fetch current user. Token may be invalid.");
          authService.logout();
          router.push('/');
          return;
        }

        // Load organization and its feeds
        try {
          const id = Number(params.id);
          if (isNaN(id)) {
            setError('Invalid organization ID');
            setLoading(false);
            return;
          }

          // Load organization details
          const orgData = await apiService.getOrganization(id);
          setOrganization(orgData);
          
          // Initialize organization form
          setOrganizationForm({
            name: orgData.name || '',
            description: orgData.description || '',
            website: orgData.website || '',
            region: orgData.region || '',
            continent: '', // We'll determine this based on the region if needed
            logo_file: null,
            logo_preview: orgData.id ? getOrganizationLogoUrl(orgData.id) : ''
          });

          // If region is set, try to find the corresponding continent
          if (orgData.region) {
            const country = getCountryByName(orgData.region);
            if (country) {
              setOrganizationForm(prev => ({
                ...prev,
                continent: country.continent
              }));
            }
          }

          // Load feeds for this organization
          const orgFeeds = await apiService.getFeedsByOrganization(id);
          setFeeds(orgFeeds);

          // Load user's followed feeds
          const userFeeds = await apiService.getUserFeeds();
          setUserFollowedFeeds(userFeeds.map(feed => feed.id));
        } catch (error) {
          console.error('Failed to load organization details:', error);
          setError('Failed to load organization details. Please try again later.');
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
  }, [router, params.id]);

  useEffect(() => {
    if (organization) {
      setFormState(prev => ({
        ...prev,
        name: organization.name || '',
      }));
    }
  }, [organization]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="flex items-center space-x-2">
          <svg className="animate-spin h-5 w-5 text-blue-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
          </svg>
          <p className="text-blue-600 font-medium">Loading organization details...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 py-8 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto">
          <div className="bg-white p-8 rounded-xl shadow-md">
            <div className="flex items-center mb-6">
              <svg className="h-8 w-8 text-red-500 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <h1 className="text-2xl font-bold text-gray-900">Error</h1>
            </div>
            <p className="text-gray-700 mb-6">{error}</p>
            <button
              onClick={() => router.push('/organizations')}
              className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Back to Organizations
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!organization) {
    return (
      <div className="min-h-screen bg-gray-50 py-8 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto">
          <div className="bg-white p-8 rounded-xl shadow-md text-center">
            <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
            </svg>
            <h3 className="mt-2 text-lg font-medium text-gray-900">Organization Not Found</h3>
            <p className="mt-1 text-gray-500">The organization you are looking for does not exist or has been removed.</p>
            <button
              onClick={() => router.push('/organizations')}
              className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Back to Organizations
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto">
        {/* Organization Header */}
        <div className="flex justify-between items-start mb-6">
          <button
            onClick={() => router.push('/organizations')}
            className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
          >
            Back to Organizations
          </button>
          {authService.getCurrentUser()?.is_admin && (
            <div className="flex space-x-2">
              <button
                onClick={() => setShowDeleteOrgModal(true)}
                className="px-4 py-2 bg-red-600 border border-transparent rounded-md shadow-sm text-sm font-medium text-white hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
              >
                Delete Organization
              </button>
            </div>
          )}
        </div>

        {/* Organization Card */}
        <div className="bg-white rounded-xl shadow-md overflow-hidden mb-8 relative p-6">
          {authService.getCurrentUser()?.is_admin && (
            <button
              onClick={() => {
                console.log('Edit organization button clicked');
                setShowEditOrgModal(true);
              }}
              className="absolute top-4 right-4 bg-white rounded-full p-2 shadow-md hover:bg-gray-100"
              aria-label="Edit organization"
            >
              <svg className="h-5 w-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
              </svg>
            </button>
          )}
          
          <div className="flex items-start">
            {/* Logo in a squircle */}
            <div className="h-20 w-20 rounded-xl overflow-hidden bg-white border border-gray-200 shadow-sm flex-shrink-0 mr-5">
              <div className="relative h-full w-full">
                <Image
                  src={organization ? getOrganizationLogoUrl(organization.id) : '/placeholder-image.jpg'}
                  alt={organization?.name || 'Organization logo'}
                  fill
                  className="object-contain"
                  priority
                  unoptimized={true}
                  onError={(e) => {
                    console.error('Error loading organization logo');
                    // Use a default placeholder if the image fails to load
                    const target = e.target as HTMLImageElement;
                    target.onerror = null; // Prevent infinite loop
                    target.src = "https://via.placeholder.com/150?text=" + encodeURIComponent(organization?.name?.charAt(0) || 'O');
                  }}
                />
              </div>
            </div>
            
            {/* Organization name */}
            <div className="flex-1">
              <h1 className="text-3xl font-bold text-gray-900 mb-2">{organization.name}</h1>
            </div>
          </div>
          
          {/* Organization details */}
          <div className="mt-6">
            {organization.description && (
              <p className="text-gray-600 mb-4">{organization.description}</p>
            )}
            <div className="flex flex-wrap gap-4">
              {organization.website && (
                <a 
                  href={organization.website} 
                  target="_blank" 
                  rel="noopener noreferrer"
                  className="flex items-center text-blue-600 hover:text-blue-800"
                >
                  <svg className="h-5 w-5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 01-9 9m9-9a9 9 0 00-9-9m9 9H3m9 9a9 9 0 01-9-9m9 9c1.657 0 3-4.03 3-9s-1.343-9-3-9m0 18c-1.657 0-3-4.03-3-9s1.343-9 3-9m-9 9a9 9 0 019-9" />
                  </svg>
                  Visit Website
                </a>
              )}
              <div className="flex items-center text-gray-600">
                <svg className="h-5 w-5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                </svg>
                Added on {new Date(organization.created_at).toLocaleDateString()}
              </div>
              {organization.region && (
                <div className="flex items-center text-gray-600">
                  <svg className="h-5 w-5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                  </svg>
                  {organization.region}
                  {(() => {
                    const country = getCountryByName(organization.region);
                    if (country) {
                      return ` (${getContinentNameByCode(country.continent)})`;
                    }
                    return '';
                  })()}
                </div>
              )}
              <div className="flex items-center text-gray-600">
                <svg className="h-5 w-5 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                </svg>
                {feeds.length} Feed{feeds.length !== 1 ? 's' : ''}
              </div>
            </div>
          </div>
        </div>

        {/* Feeds Section */}
        <div className="mb-6">
          <h2 className="text-2xl font-bold text-gray-900 mb-4">Feeds</h2>
          {feeds.length === 0 ? (
            <div className="bg-white p-8 rounded-xl shadow-md text-center">
              <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M6 5c7.18 0 13 5.82 13 13M6 11a7 7 0 017 7m-6 0a1 1 0 11-2 0 1 1 0 012 0z" />
              </svg>
              <h3 className="mt-2 text-lg font-medium text-gray-900">No feeds available</h3>
              <p className="mt-1 text-gray-500">This organization doesn't have any RSS feeds yet.</p>
              {authService.getCurrentUser()?.is_admin && (
                <button
                  onClick={handleAddFeedClick}
                  className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                >
                  Add Feed
                </button>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {feeds.map((feed) => (
                <div key={feed.id} className={`bg-white rounded-xl shadow-md overflow-hidden hover:shadow-lg transition-shadow duration-300 relative ${!feed.is_active ? 'opacity-60 border border-red-300' : ''}`}>
                  {!feed.is_active && (
                    <div className="absolute inset-0 flex items-center justify-center z-20 pointer-events-none">
                      <span className="px-3 py-1 bg-red-100 text-red-800 rounded-full text-sm font-semibold">Inactive</span>
                    </div>
                  )}
                  <div className={`h-3 ${feed.is_active ? 'bg-orange-500' : 'bg-gray-400'}`}></div>
                  {authService.getCurrentUser()?.is_admin && (
                    <>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleEditFeedClick(feed);
                        }}
                        className="absolute top-4 left-4 bg-white rounded-full p-1.5 shadow-sm hover:bg-gray-100 z-10"
                        aria-label="Edit feed"
                      >
                        <svg className="h-4 w-4 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
                        </svg>
                      </button>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeleteFeedClick(feed);
                        }}
                        className="absolute top-4 right-4 bg-white rounded-full p-1.5 shadow-sm hover:bg-red-100 z-10"
                        aria-label="Delete feed"
                      >
                        <svg className="h-4 w-4 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                        </svg>
                      </button>
                      <div className="absolute top-4 right-16 z-10">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleToggleFeedActive(feed.id, feed.is_active);
                          }}
                          className={`relative inline-flex h-6 w-11 items-center rounded-full focus:outline-none ${feed.is_active ? 'bg-green-500' : 'bg-gray-300'}`}
                          aria-label={feed.is_active ? "Deactivate feed" : "Activate feed"}
                          aria-pressed={feed.is_active}
                          disabled={formState.isSubmitting}
                        >
                          <span className="sr-only">{feed.is_active ? "Deactivate feed" : "Activate feed"}</span>
                          <span 
                            className={`${feed.is_active ? 'translate-x-6' : 'translate-x-1'} inline-block h-4 w-4 transform rounded-full bg-white transition-transform`} 
                          />
                        </button>
                      </div>
                    </>
                  )}
                  <div className="p-6">
                    <div className="flex items-center mb-4">
                      <div className={`h-10 w-10 rounded-full ${feed.is_active ? 'bg-orange-100' : 'bg-gray-100'} flex items-center justify-center mr-3`}>
                        <svg className={`h-6 w-6 ${feed.is_active ? 'text-orange-600' : 'text-gray-500'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 5c7.18 0 13 5.82 13 13M6 11a7 7 0 017 7m-6 0a1 1 0 11-2 0 1 1 0 012 0z" />
                        </svg>
                      </div>
                      <h3 className="text-lg font-semibold text-gray-900 truncate">{feed.title}</h3>
                    </div>
                    
                    {feed.description && (
                      <p className="text-sm text-gray-600 mb-4 line-clamp-2">{feed.description}</p>
                    )}
                    
                    <div className="text-sm text-gray-500 mb-4 truncate">
                      <span className="font-medium">URL:</span> {feed.url}
                    </div>
                    
                    <div className="flex justify-between items-center">
                      <a
                        href={feed.url}
                        target="_blank"
                        rel="noopener noreferrer" 
                        className={`text-sm ${feed.is_active ? 'text-blue-600 hover:text-blue-800' : 'text-gray-500'} flex items-center`}
                      >
                        <svg className="h-4 w-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                        </svg>
                        Open Feed
                      </a>
                      
                      {!authService.getCurrentUser()?.is_admin && (
                        <span className={`inline-flex h-6 items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${feed.is_active ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-800'}`}>
                          {feed.is_active ? 'Active' : 'Inactive'}
                        </span>
                      )}
                    </div>
                    
                    <div className="mt-4 flex justify-between items-center">
                      <div className="text-xs text-gray-500">
                        Added on {new Date(feed.created_at).toLocaleDateString()}
                      </div>
                      
                      <button
                        onClick={() => handleToggleFollowFeed(feed.id)}
                        className={`px-3 py-1 text-xs font-medium rounded-full ${
                          userFollowedFeeds.includes(feed.id)
                            ? 'bg-blue-100 text-blue-800 hover:bg-blue-200'
                            : 'bg-gray-100 text-gray-800 hover:bg-gray-200'
                        }`}
                      >
                        {userFollowedFeeds.includes(feed.id) ? 'Following' : 'Follow'}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
              
              {/* Add Feed Card for Admins */}
              {authService.getCurrentUser()?.is_admin && (
                <div 
                  onClick={handleAddFeedClick}
                  className="bg-white rounded-xl shadow-md overflow-hidden hover:shadow-lg transition-shadow duration-300 border-2 border-dashed border-gray-300 flex flex-col items-center justify-center p-6 cursor-pointer hover:border-blue-500 hover:bg-blue-50"
                >
                  <div className="h-16 w-16 rounded-full bg-blue-100 flex items-center justify-center mb-4">
                    <svg className="h-8 w-8 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                    </svg>
                  </div>
                  <h3 className="text-lg font-semibold text-gray-900">Add New Feed</h3>
                  <p className="text-sm text-gray-500 text-center mt-2">
                    Add a new RSS feed for {organization.name}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Edit Organization Modal */}
        {showEditOrgModal && (
          <div className="fixed inset-0 backdrop-blur-sm bg-black/30 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-lg shadow-xl max-w-md w-full overflow-hidden">
              <div className="px-6 py-4 bg-gray-50 border-b border-gray-200 flex justify-between items-center">
                <h3 className="text-lg font-medium text-gray-900">Edit Organization</h3>
                <button
                  onClick={() => setShowEditOrgModal(false)}
                  className="text-gray-400 hover:text-gray-500"
                >
                  <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
              <div className="p-6">
                {formError && (
                  <div className="mb-4 p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg">
                    {formError}
                  </div>
                )}
                <div className="space-y-4">
                  <div>
                    <label htmlFor="name" className="block text-sm font-medium text-gray-700 mb-1">
                      Organization Name <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      id="name"
                      name="name"
                      value={organizationForm.name}
                      onChange={handleEditOrgFormChange}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                      required
                    />
                  </div>
                  <div>
                    <label htmlFor="description" className="block text-sm font-medium text-gray-700 mb-1">
                      Description
                    </label>
                    <textarea
                      id="description"
                      name="description"
                      value={organizationForm.description}
                      onChange={handleEditOrgFormChange}
                      rows={3}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                    />
                  </div>
                  <div>
                    <label htmlFor="website" className="block text-sm font-medium text-gray-700 mb-1">
                      Website
                    </label>
                    <input
                      type="url"
                      id="website"
                      name="website"
                      value={organizationForm.website}
                      onChange={handleEditOrgFormChange}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                      placeholder="https://example.com"
                    />
                  </div>
                  <div>
                    <label htmlFor="region" className="block text-sm font-medium text-gray-700 mb-1">
                      Country/Region
                    </label>
                    <select
                      id="region"
                      name="region"
                      value={organizationForm.region}
                      onChange={(e) => {
                        const selectedCountry = getCountryByName(e.target.value);
                        setOrganizationForm({
                          ...organizationForm,
                          region: e.target.value,
                          continent: selectedCountry?.continent || ''
                        });
                      }}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                    >
                      <option value="">Select a country</option>
                      {countries.map((country) => (
                        <option key={country.code} value={country.name}>
                          {country.name}
                        </option>
                      ))}
                    </select>
                    {organizationForm.continent && (
                      <p className="mt-1 text-sm text-blue-600">
                        Continent: {getContinentNameByCode(organizationForm.continent)}
                      </p>
                    )}
                  </div>
                  <div>
                    <label htmlFor="logo_file" className="block text-sm font-medium text-gray-700 mb-1">
                      Logo Image
                    </label>
                    <input
                      type="file"
                      id="logo_file"
                      name="logo_file"
                      accept="image/*"
                      onChange={handleLogoChange}
                      className="block w-full text-gray-900 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-medium file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
                    />
                    <p className="mt-1 text-sm text-blue-600">Upload a logo image for the organization</p>
                    
                    {/* Logo Preview */}
                    {organizationForm.logo_preview && (
                      <div className="mt-2">
                        <p className="text-sm font-medium text-blue-600 mb-1">Preview:</p>
                        <div className="h-24 w-24 rounded-full overflow-hidden bg-gray-100">
                          <img 
                            src={organizationForm.logo_preview} 
                            alt="Logo preview" 
                            className="h-full w-full object-cover" 
                          />
                        </div>
                      </div>
                    )}
                  </div>
                </div>
                <div className="mt-6 flex justify-end space-x-3">
                  <button
                    type="button"
                    onClick={() => setShowEditOrgModal(false)}
                    className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleUpdateOrganization}
                    disabled={formState.isSubmitting}
                    className="inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                  >
                    {formState.isSubmitting ? (
                      <>
                        <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        Updating...
                      </>
                    ) : 'Update Organization'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Edit Feed Modal */}
        {showEditFeedModal && (
          <div className="fixed inset-0 backdrop-blur-sm bg-black/30 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-lg shadow-xl max-w-md w-full overflow-hidden">
              <div className="px-6 py-4 bg-gray-50 border-b border-gray-200 flex justify-between items-center">
                <h3 className="text-lg font-medium text-gray-900">Edit Feed</h3>
                <button
                  onClick={() => setShowEditFeedModal(false)}
                  className="text-gray-400 hover:text-gray-500"
                >
                  <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
              <div className="p-6">
                {formError && (
                  <div className="mb-4 p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg">
                    {formError}
                  </div>
                )}
                <div className="space-y-4">
                  <div>
                    <label htmlFor="title" className="block text-sm font-medium text-gray-700 mb-1">
                      Feed Title <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      id="title"
                      name="title"
                      value={feedForm.title}
                      onChange={handleFeedFormChange}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                      required
                    />
                  </div>
                  <div>
                    <label htmlFor="url" className="block text-sm font-medium text-gray-700 mb-1">
                      Feed URL <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="url"
                      id="url"
                      name="url"
                      value={feedForm.url}
                      onChange={handleFeedFormChange}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                      required
                    />
                    <p className="mt-1 text-sm text-gray-700">Enter the full RSS feed URL including http:// or https://</p>
                  </div>
                  <div>
                    <label htmlFor="description" className="block text-sm font-medium text-gray-700 mb-1">
                      Description
                    </label>
                    <textarea
                      id="description"
                      name="description"
                      value={feedForm.description}
                      onChange={handleFeedFormChange}
                      rows={3}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                    />
                  </div>
                </div>
                <div className="mt-6 flex justify-end space-x-3">
                  <button
                    type="button"
                    onClick={() => setShowEditFeedModal(false)}
                    className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleUpdateFeed}
                    disabled={formState.isSubmitting || validatingRss}
                    className="inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                  >
                    {formState.isSubmitting || validatingRss ? (
                      <>
                        <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        {validatingRss ? 'Validating...' : 'Updating...'}
                      </>
                    ) : 'Update Feed'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Add Feed Modal */}
        {showAddFeedModal && (
          <div className="fixed inset-0 backdrop-blur-sm bg-black/30 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-lg shadow-xl max-w-md w-full overflow-hidden">
              <div className="px-6 py-4 bg-gray-50 border-b border-gray-200 flex justify-between items-center">
                <h3 className="text-lg font-medium text-gray-900">Add New Feed</h3>
                <button
                  onClick={() => setShowAddFeedModal(false)}
                  className="text-gray-400 hover:text-gray-500"
                >
                  <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
              <div className="p-6">
                {formError && (
                  <div className="mb-4 p-4 bg-red-50 border border-red-200 text-red-700 rounded-lg">
                    {formError}
                  </div>
                )}
                <div className="space-y-4">
                  <div>
                    <label htmlFor="title" className="block text-sm font-medium text-gray-700 mb-1">
                      Feed Title <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="text"
                      id="title"
                      name="title"
                      value={feedForm.title}
                      onChange={handleFeedFormChange}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                      required
                    />
                  </div>
                  <div>
                    <label htmlFor="url" className="block text-sm font-medium text-gray-700 mb-1">
                      Feed URL <span className="text-red-500">*</span>
                    </label>
                    <input
                      type="url"
                      id="url"
                      name="url"
                      value={feedForm.url}
                      onChange={handleFeedFormChange}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                      placeholder="https://example.com/feed.xml"
                      required
                    />
                    <p className="mt-1 text-sm text-gray-700">Enter the full RSS feed URL including http:// or https://</p>
                  </div>
                  <div>
                    <label htmlFor="description" className="block text-sm font-medium text-gray-700 mb-1">
                      Description
                    </label>
                    <textarea
                      id="description"
                      name="description"
                      value={feedForm.description}
                      onChange={handleFeedFormChange}
                      rows={3}
                      className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm text-gray-900"
                    />
                  </div>
                </div>
                <div className="mt-6 flex justify-end space-x-3">
                  <button
                    type="button"
                    onClick={() => setShowAddFeedModal(false)}
                    className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleAddFeed}
                    disabled={formState.isSubmitting || validatingRss}
                    className="inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                  >
                    {formState.isSubmitting || validatingRss ? (
                      <>
                        <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        {validatingRss ? 'Validating...' : 'Adding...'}
                      </>
                    ) : 'Add Feed'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Delete Feed Confirmation Modal */}
        {showDeleteModal && (
          <div className="fixed inset-0 backdrop-blur-sm bg-white/10 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-lg shadow-xl max-w-md w-full overflow-hidden">
              {deleteStatus ? (
                <div className="p-6">
                  <div className="flex justify-center mb-4">
                    {deleteStatus.success ? (
                      <div className="h-12 w-12 rounded-full bg-green-100 flex items-center justify-center">
                        <svg className="h-6 w-6 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                        </svg>
                      </div>
                    ) : (
                      <div className="h-12 w-12 rounded-full bg-red-100 flex items-center justify-center">
                        <svg className="h-6 w-6 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                        </svg>
                      </div>
                    )}
                  </div>
                  <h3 className="text-lg font-medium text-center text-gray-900 mb-2">
                    {deleteStatus.success ? 'Feed Deleted Successfully' : 'Failed to Delete Feed'}
                  </h3>
                  <p className="text-gray-500 text-center mb-6">{deleteStatus.message}</p>
                  <div className="flex justify-center">
                    <button
                      type="button"
                      onClick={closeDeleteModal}
                      className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      Close
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  <div className="px-6 py-4 bg-gray-50 border-b border-gray-200 flex justify-between items-center">
                    <h3 className="text-lg font-medium text-gray-900">Confirm Delete</h3>
                    <button
                      onClick={() => setShowDeleteModal(false)}
                      className="text-gray-400 hover:text-gray-500"
                    >
                      <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </div>
                  <div className="p-6">
                    <div className="flex items-center mb-4">
                      <div className="h-12 w-12 rounded-full bg-red-100 flex items-center justify-center mr-4">
                        <svg className="h-6 w-6 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                        </svg>
                      </div>
                      <div>
                        <h3 className="text-lg font-medium text-gray-900">Delete Feed</h3>
                        <p className="text-gray-500">Are you sure you want to delete this feed? This action cannot be undone.</p>
                      </div>
                    </div>
                    
                    {selectedFeed && (
                      <div className="bg-gray-50 p-4 rounded-md mb-6">
                        <div className="mb-2">
                          <span className="text-sm font-medium text-gray-500">Feed Title:</span>
                          <p className="text-gray-900">{selectedFeed.title}</p>
                        </div>
                        <div>
                          <span className="text-sm font-medium text-gray-500">URL:</span>
                          <p className="text-gray-900 break-all">{selectedFeed.url}</p>
                        </div>
                      </div>
                    )}
                    
                    <div className="flex justify-end space-x-3">
                      <button
                        type="button"
                        onClick={() => setShowDeleteModal(false)}
                        className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        onClick={handleDeleteFeed}
                        disabled={formState.isSubmitting}
                        className="inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-red-600 hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500 disabled:opacity-50"
                      >
                        {formState.isSubmitting ? (
                          <>
                            <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                            </svg>
                            Deleting...
                          </>
                        ) : 'Delete Feed'}
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        {/* Delete Organization Confirmation Modal */}
        {showDeleteOrgModal && (
          <div className="fixed inset-0 backdrop-blur-sm bg-white/10 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-lg shadow-xl max-w-md w-full overflow-hidden">
              <div className="px-6 py-4 bg-gray-50 border-b border-gray-200 flex justify-between items-center">
                <h3 className="text-lg font-medium text-gray-900">Confirm Delete</h3>
                <button
                  onClick={() => setShowDeleteOrgModal(false)}
                  className="text-gray-400 hover:text-gray-500"
                >
                  <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
              <div className="p-6">
                <div className="flex items-center mb-4">
                  <div className="h-12 w-12 rounded-full bg-red-100 flex items-center justify-center mr-4">
                    <svg className="h-6 w-6 text-red-600" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                    </svg>
                  </div>
                  <div>
                    <h3 className="text-lg font-medium text-gray-900">Delete Organization</h3>
                    <p className="text-gray-500">Are you sure you want to delete this organization? This action cannot be undone, and will also delete all associated feeds.</p>
                  </div>
                </div>
                
                <div className="bg-gray-50 p-4 rounded-md mb-6">
                  <div className="mb-2">
                    <span className="text-sm font-medium text-gray-500">Organization Name:</span>
                    <p className="text-gray-900">{organization.name}</p>
                  </div>
                  <div>
                    <span className="text-sm font-medium text-gray-500">Total Feeds:</span>
                    <p className="text-gray-900">{feeds.length}</p>
                  </div>
                </div>
                
                <div className="flex justify-end space-x-3">
                  <button
                    type="button"
                    onClick={() => setShowDeleteOrgModal(false)}
                    className="px-4 py-2 bg-white border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleDeleteOrganization}
                    disabled={formState.isSubmitting}
                    className="inline-flex justify-center items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-red-600 hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500 disabled:opacity-50"
                  >
                    {formState.isSubmitting ? (
                      <>
                        <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        Deleting...
                      </>
                    ) : 'Delete Organization'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
} 