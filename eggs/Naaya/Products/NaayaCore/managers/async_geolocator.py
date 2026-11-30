import logging
import time
import transaction
from ZODB.POSException import ConflictError
from Acquisition import aq_base
from BTrees.OOBTree import OOTreeSet
from naaya.core.zope2util import path_in_site
from Products.NaayaCore.GeoMapTool.managers import geocoding
from datetime import datetime, timedelta
from Products.NaayaCore.SchemaTool.widgets.geo import Geo
from naaya.core.ggeocoding import GeocoderServiceError
LOG = logging.getLogger(__name__)


def get_geolocation_queue(site):
    """ The site's queue of object paths to geolocate, as an OOTreeSet """
    queue = getattr(aq_base(site), 'geolocation_queue', None)
    if not isinstance(queue, OOTreeSet):
        # a tree set resolves concurrent adds and removes of different paths
        site.geolocation_queue = OOTreeSet(queue or [])
        queue = site.geolocation_queue
    return queue


def queue_for_geolocation(obj):
    site = obj.getSite()
    get_geolocation_queue(site).insert(
        '/' + site.getId() + '/' + path_in_site(obj))


def _commit():
    """ Commit, or abort on a conflict and return False """
    try:
        transaction.commit()
    except ConflictError:
        transaction.abort()
        LOG.info('Conflict while geolocating; the next heartbeat retries')
        return False
    return True


def _dequeue(queue, site_path):
    try:
        queue.remove(site_path)
    except KeyError:
        pass


def _cron_geolocate(site, heartbeat):

    queue = getattr(aq_base(site), 'geolocation_queue', None)
    if queue is None or not list(queue):
        return
    # Google restricts geolocation to 2500 requests per site
    # per day so when reached we need to wait a day
    when = heartbeat.when
    previous = getattr(site, 'previous_geolocation', None)
    if not previous or when > previous + timedelta(hours=1):
        geolocate_queue(site)


def geolocate_queue(site):
    queue = get_geolocation_queue(site)
    for site_path in list(queue):
        try:
            obj = site.unrestrictedTraverse(site_path)
        except KeyError:
            # the object is not there anymore
            _dequeue(queue, site_path)
            LOG.debug('object not found %s' % site_path)
            if not _commit():
                return
            continue
        lat = obj.geo_location.lat
        lon = obj.geo_location.lon
        address = obj.geo_location.address.replace(u'\x81', '')
        if address and not (lat and lon):
            try:
                # Google also restricts requests per second, so we need
                # to be careful for this, too
                time.sleep(2)
                lat, lon = geocoding.location_geocode(address.encode('utf-8'))
                if lat and lon:
                    obj.geo_location = Geo(lat, lon, address)
                    obj.recatalogNyObject(obj)
                _dequeue(queue, site_path)
                LOG.info('coodrdinates %s and %s found for %s' %
                         (lat, lon, address))
                if not _commit():
                    return
            except GeocoderServiceError, e:
                if 'ZERO_RESULTS' in e.args[0]:
                    LOG.info('coodrdinates not found for %s' % address)
                    _dequeue(queue, site_path)
                elif 'error_message' in e.args[0]:
                    LOG.info('Geocoding error %s for %s' % (e.args[0],
                                                            address))
                    _dequeue(queue, site_path)
                elif 'quota' in e.args[0]:
                    LOG.info(e)
                    site.previous_geolocation = datetime.now()
                    site._p_changed = True
                    break
                else:
                    LOG.info(e)
                    break
        else:
            LOG.info('object already geolocated %s' % site_path)
            _dequeue(queue, site_path)
            if not _commit():
                return
