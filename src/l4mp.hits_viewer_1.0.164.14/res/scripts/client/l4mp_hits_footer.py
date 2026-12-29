"""Add the Battle Hits command to the stock garage footer model."""
import logging
from weakref import WeakSet


_log = logging.getLogger('L4mp.HitsFooter')


class FooterBinding(object):
    def __init__(self, get_manager):
        from gui.impl.lobby.page import lobby_footer

        self.get_manager = get_manager
        self.ready = WeakSet()
        self.module = lobby_footer
        footer = lobby_footer.LobbyFooter
        self.original_model = lobby_footer.DefaultModel
        self.original_events = footer._getEvents
        self.original_finalize = footer._finalize
        base_model = self.original_model
        binding = self

        class HitsFooterModel(base_model):
            __slots__ = ('onL4mpHitsReady', 'onL4mpHitsOpen')

            def __init__(self):
                super(HitsFooterModel, self).__init__(properties=3, commands=3)

            def _initialize(self):
                super(HitsFooterModel, self)._initialize()
                self._addBoolProperty('l4mpHitsVisible', False)
                self._addBoolProperty('l4mpHitsReviewOpen', False)
                self.onL4mpHitsReady = self._addCommand('onL4mpHitsReady')
                self.onL4mpHitsOpen = self._addCommand('onL4mpHitsOpen')

            def set_hits_state(self, visible, review_open):
                self._setBool(1, visible)
                self._setBool(2, review_open)

        def get_events(view):
            events = binding.original_events(view)
            model = view.viewModel
            if not isinstance(model, HitsFooterModel):
                return events
            return events + (
                (model.onL4mpHitsReady, lambda *args: binding.mounted(view)),
                (model.onL4mpHitsOpen, lambda *args: binding.open_viewer()),
            )

        def finalize(view):
            binding.ready.discard(view)
            return binding.original_finalize(view)

        self.model = lobby_footer.DefaultModel = HitsFooterModel
        self.events = footer._getEvents = get_events
        self.finalize = footer._finalize = finalize

    def mounted(self, view):
        self.ready.add(view)
        _log.info('Battle Hits button mounted in the garage footer')
        manager = self.get_manager()
        if manager is not None:
            manager.sync()

    def open_viewer(self):
        manager = self.get_manager()
        if manager is not None:
            _log.info('Battle Hits opened from the garage footer')
            manager.open_viewer()
            self.refresh(manager)

    def refresh(self, manager):
        garage = manager.garage()
        review_open = garage and manager.viewer is not None
        for view in self.ready:
            view.viewModel.set_hits_state(garage and not review_open, review_open)
        return bool(self.ready)

    def uninstall(self):
        for view in self.ready:
            view.viewModel.set_hits_state(False, False)
        self.ready.clear()
        footer = self.module.LobbyFooter
        if self.module.DefaultModel is self.model:
            self.module.DefaultModel = self.original_model
        if footer._getEvents.im_func is self.events:
            footer._getEvents = self.original_events.im_func
        if footer._finalize.im_func is self.finalize:
            footer._finalize = self.original_finalize.im_func
