"""Transactional organization commands. Keep inverse changes in the local session only."""
from dataclasses import dataclass, field
from uuid import uuid4


@dataclass
class Change:
    label: str
    token: str = field(default_factory=lambda: str(uuid4()))
    added: list = field(default_factory=list)
    removed: list = field(default_factory=list)
    moved: tuple = ()
    deleted_node: tuple = ()
    forgotten: tuple = ()

    def reverse(self, db):
        if self.moved:
            key, old, new = self.moved
            move_node(db, key, new, old)
        if self.deleted_node:
            db.execute('INSERT INTO nodes(id,parent,kind,name) VALUES (?,?,?,?)', self.deleted_node)
        if self.forgotten:
            db.execute('''INSERT INTO images(id,path,path_key,kind,title,bytes,stamp,tags,notes,added,thumb,details)
                          VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''', self.forgotten)
        for link in self.added:
            result = db.execute('DELETE FROM membership WHERE dataset=? AND image=?', link)
            if not result.rowcount:
                raise ValueError('A link changed elsewhere. Refresh the catalog.')
        db.executemany('INSERT OR IGNORE INTO membership(dataset,image) VALUES (?,?)', self.removed)


def container(db, key):
    row = db.execute('SELECT * FROM nodes WHERE id=?', (key,)).fetchone()
    if not row:
        raise ValueError('Collection unavailable. Refresh the catalog.')
    return row


def move_node(db, key, previous, destination):
    row = container(db, key)
    if row['kind'] == 'project' or container(db, destination)['kind'] == 'dataset':
        raise ValueError('Choose a project or folder as the destination.')
    if row['parent'] != previous:
        raise ValueError('This collection has already moved. Refresh the catalog.')
    if previous == destination:
        raise ValueError('Choose a different destination.')
    seen = {key}
    ancestor = destination
    while ancestor:
        if ancestor in seen:
            raise ValueError('A folder cannot be moved into itself or its descendants.')
        seen.add(ancestor)
        ancestor = container(db, ancestor)['parent']
    if db.execute('SELECT 1 FROM nodes WHERE parent=? AND name=?', (destination, row['name'])).fetchone():
        raise ValueError('That destination already contains this name. Rename one collection first.')
    db.execute('UPDATE nodes SET parent=? WHERE id=?', (destination, key))
    return Change('Moved ' + row['name'], moved=(key, previous, destination))


def arrange(db, mode, keys, source, target):
    if mode not in ('move', 'copy', 'remove') or not isinstance(keys, list) or not keys:
        raise ValueError('Choose images and an action.')
    if not all(isinstance(k, str) for k in keys):
        raise ValueError('Invalid selection.')
    if mode == 'copy':
        source = None
    if mode == 'remove':
        target = None
    if source == target or (mode != 'copy' and not source) or (mode != 'remove' and not target):
        raise ValueError('Choose a valid source and a different destination.')
    for key in (source, target):
        if key and container(db, key)['kind'] != 'dataset':
            raise ValueError('Images can only be linked to datasets.')
    change = Change('')
    for key in dict.fromkeys(keys):
        if not db.execute('SELECT 1 FROM images WHERE id=?', (key,)).fetchone():
            raise ValueError('An image is unavailable. Refresh the catalog.')
        if source:
            result = db.execute('DELETE FROM membership WHERE dataset=? AND image=?', (source, key))
            if not result.rowcount:
                raise ValueError('The source no longer contains every selected image. Refresh the catalog.')
            change.removed.append((source, key))
        if target:
            result = db.execute('INSERT OR IGNORE INTO membership(dataset,image) VALUES (?,?)', (target, key))
            if result.rowcount:
                change.added.append((target, key))
    # A destination link may have existed before the move. Never undo that link.
    count = len(change.removed or change.added)
    if not count:
        return None
    verb = {'copy': 'Linked', 'move': 'Moved', 'remove': 'Removed'}[mode]
    change.label = f'{verb} {count} image{"s" if count != 1 else ""}'
    return change
