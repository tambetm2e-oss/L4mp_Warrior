"""Read the material of a decoded contact using the live collision component."""
from __future__ import print_function
from l4mp_hits_data import number


def add_armor(vehicle, collisions, native_points, snapshots):
    if getattr(vehicle.appearance, 'collisions', None) is not collisions:
        return
    for contact, snapshot in zip(native_points, snapshots):
        if contact.isDynCollision or 'position' not in snapshot:
            continue
        normal = contact.normal
        if normal.length < 0.99:
            continue
        position = contact.matrix.translation
        offset = normal * 0.04
        distance, surface, surface_normal, material_id = collisions.collideLocal(
            contact.componentIdx, position + offset, position - offset)
        if distance < 0 or (surface - position).length > 0.012:
            continue
        if sum(normal[i] * surface_normal[i] for i in range(3)) < 0.95:
            continue
        material = vehicle.getMatinfo(contact.componentIdx, material_id)
        armor = number(getattr(material, 'armor', None), 10000)
        if armor is not None and armor > 0:
            snapshot['nominal_armor_mm'] = armor
