from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import DogLogCoordinator


class DogLogEntity(CoordinatorEntity[DogLogCoordinator]):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DogLogCoordinator,
        pet_id: str,
        pack_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._pet_id = pet_id
        self._pack_id = pack_id

    @property
    def device_info(self) -> DeviceInfo:
        pet_name = self.coordinator.data[self._pet_id]["name"]
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self._pack_id}_{self._pet_id}")},
            name=pet_name,
            manufacturer="DogLog",
            model="Dog",
        )
