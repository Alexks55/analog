"""Remove replaced media only after the database transaction has committed."""

from django.db import transaction
from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver
from .models import User, Photo, Message


def delete_after_commit(field):
    if field and field.name:
        storage, name = field.storage, field.name
        transaction.on_commit(lambda: storage.delete(name))


@receiver(post_delete, sender=Photo)
def photo_deleted(sender, instance, **kwargs):
    delete_after_commit(instance.image)


@receiver(post_delete, sender=Message)
def message_deleted(sender, instance, **kwargs):
    delete_after_commit(instance.image)


@receiver(pre_save, sender=User)
def remember_avatar(sender, instance, **kwargs):
    if instance.pk:
        old = User.objects.filter(pk=instance.pk).only("avatar").first()
        if old and old.avatar.name != instance.avatar.name:
            instance._replaced_avatar = old.avatar


@receiver(post_save, sender=User)
def avatar_saved(sender, instance, **kwargs):
    previous = getattr(instance, "_replaced_avatar", None)
    if previous:
        delete_after_commit(previous)
        del instance._replaced_avatar


@receiver(post_delete, sender=User)
def user_deleted(sender, instance, **kwargs):
    delete_after_commit(instance.avatar)
