""" Events
"""

from Acquisition import aq_base
from zope import event as zope_event
from OFS.event import ObjectWillBeRemovedEvent, ObjectClonedEvent
from zope.container.interfaces import IObjectRemovedEvent, IObjectAddedEvent
from zope.container.contained import (ObjectMovedEvent,
                                      ObjectRemovedEvent,
                                      ObjectAddedEvent,)
from OFS.interfaces import IObjectWillBeAddedEvent, IObjectWillBeRemovedEvent

#
# Debug
#


def printEvent(obj, evt):
    print "================"
    print [obj], [evt]
#
# NyFSFile
#


def _handle_obj_version(obj, event_class, *args, **kwargs):
    """ Notify event on obj.version """

    if 'version' not in obj.__dict__.keys():
        return
    version = getattr(obj, 'version', None)
    if not version:
        return
    zope_event.notify(event_class(version, *args, **kwargs))


def _handle_obj_versions(obj, event_class, *args, **kwargs):
    """ Notify event on obj.versions """

    getVersionsContainer = getattr(obj, 'getVersionsContainer', None)
    if not getVersionsContainer:
        return
    versions = getVersionsContainer()
    zope_event.notify(event_class(versions, *args, **kwargs))


def has_stored_file(obj):
    """ False for a file object without data, e.g. an empty publication """
    base = aq_base(obj)
    return hasattr(base, '_bfile') or hasattr(base, '_ext_file')


def afterAddNyFSFile(obj, event):
    """ Added """

    stored = has_stored_file(obj)
    if stored:
        ext_file = obj.get_data(as_string=False)
        ext_file_id = ext_file.getId()
    if IObjectRemovedEvent.providedBy(event):
        _handle_obj_version(obj, ObjectRemovedEvent, obj)
        _handle_obj_versions(obj, ObjectRemovedEvent, obj)
        if stored:
            zope_event.notify(ObjectRemovedEvent(ext_file, obj))
        return
    if IObjectAddedEvent.providedBy(event):
        _handle_obj_version(obj, ObjectAddedEvent, obj, 'version')
        _handle_obj_versions(obj, ObjectAddedEvent, obj, 'versions')
        if stored:
            zope_event.notify(ObjectAddedEvent(ext_file, obj, ext_file_id))
        return
    _handle_obj_version(obj, ObjectMovedEvent, obj, 'version', obj, 'version')
    _handle_obj_versions(obj, ObjectMovedEvent,
                         obj, 'versions', obj, 'versions')
    if stored:
        zope_event.notify(ObjectMovedEvent(
            ext_file, obj, ext_file_id, obj, ext_file_id))


def afterCloneNyFSFile(obj, event):
    """ Copy & Paste"""

    _handle_obj_version(obj, ObjectClonedEvent)
    _handle_obj_versions(obj, ObjectClonedEvent)
    if has_stored_file(obj):
        zope_event.notify(ObjectClonedEvent(obj.get_data(as_string=False)))


def beforeDeleteNyFSFile(obj, event):
    """ Delete NyFSFile """

    # Notify object
    _handle_obj_version(obj, ObjectWillBeRemovedEvent, obj, 'version')
    _handle_obj_versions(obj, ObjectWillBeRemovedEvent, obj, 'versions')
    if not has_stored_file(obj):
        return
    ext_file = obj.get_data(as_string=False)
    zope_event.notify(ObjectWillBeRemovedEvent(
        ext_file, obj, ext_file.getId()))
#
# NyItem
#


def beforeMoveNyItem(obj, event):
    """A NyItem will be moved."""

    if not (IObjectWillBeAddedEvent.providedBy(event) or
            IObjectWillBeRemovedEvent.providedBy(event)):
        obj.uncatalogNyObject(obj)


def modifiedNyItem(obj, event):
    if not IObjectRemovedEvent.providedBy(event):
        # a NyItem was added to a container
        obj.catalogNyObject(obj)
    if not IObjectRemovedEvent.providedBy(event) and \
       not IObjectAddedEvent.providedBy(event):
        # a NyItem was moved.
        obj.catalogNyObject(obj)
#
# NyContainer
#


def beforeMoveNyContainer(obj, event):
    """A NyContainer will be moved."""

    if not (IObjectWillBeAddedEvent.providedBy(event) or
            IObjectWillBeRemovedEvent.providedBy(event)):
        obj.uncatalogNyObject(obj)


def modifiedNyContainer(obj, event):
    if not IObjectRemovedEvent.providedBy(event):
        # a NyContainer was added to a container
        obj.catalogNyObject(obj)
    if not IObjectRemovedEvent.providedBy(event) and \
       not IObjectAddedEvent.providedBy(event):
        # a NyContainer was moved.
        obj.catalogNyObject(obj)
