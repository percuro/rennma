/** Where the galaxy is, with the star that is chosen or as the list. */

export const HISTORY_PATH = '/history';
export const GALAXY_PATH = '/history/galaxy';

export const galaxyAddress = ({ star, list }: { star?: number; list?: boolean } = {}) => GALAXY_PATH + (star !== undefined ? `?star=${star}` : list ? '?list' : '');
