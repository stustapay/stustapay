"""
Defines the interface for the handlers for the various TSEs
"""

import abc
import dataclasses
import typing
from collections.abc import AsyncGenerator


@dataclasses.dataclass
class TSESignatureRequest:
    order_id: int
    till_id: int
    process_type: str
    process_data: str


@dataclasses.dataclass
class TSEMasterData:
    tse_serial: str
    tse_hashalgo: str
    tse_time_format: str
    tse_public_key: str
    tse_certificate: str
    tse_tse_description: str
    tse_certificate_date: str
    tse_process_data_encoding: str


@dataclasses.dataclass
class TSESignature:
    tse_transaction: str
    tse_signaturenr: str
    tse_start: str
    tse_end: str
    tse_signature: str
    tse_duration: typing.Optional[float] = None


class TSEHandler(abc.ABC):
    """
    Abstract base class for various TSE handlers (e.g. DieboldNixdorfUSB)
    """

    @abc.abstractmethod
    async def start(self) -> bool:
        """
        Starts communication with the TSE.

        This method shall only return when requests such as register_client_id()
        can be sent to the TSE.

        This method shall return True if the TSE was started successfully.
        On failure, awaiting stop() will yield the exception.

        Can only be called once.
        """
        raise NotImplementedError()

    @abc.abstractmethod
    async def stop(self):
        """
        Stops communication with the TSE
        """
        raise NotImplementedError()

    async def __aenter__(self):
        start_result = await self.start()
        if start_result:
            return self
        else:
            return None

    async def __aexit__(self, *_):
        await self.stop()

    @abc.abstractmethod
    async def register_client_id(self, client_id: str):
        """
        Registers a client ID with this TSE module.
        This enables the TSE to sign order for this client ID in the future.
        """
        raise NotImplementedError()

    @abc.abstractmethod
    async def deregister_client_id(self, client_id: str):
        """
        Deregisters a client ID from this TSE module.
        This means that the TSE will no longer be able to sign orders
        from this Client ID in the future.
        """

    @abc.abstractmethod
    async def sign(self, request: TSESignatureRequest) -> TSESignature:
        """
        Signs the given request using the TSE,
        returning the signature object.
        """
        raise NotImplementedError()

    @abc.abstractmethod
    async def get_client_ids(self) -> list[str]:
        """
        Returns all registered client ids.
        """
        raise NotImplementedError()

    @abc.abstractmethod
    def export(self, offset: int) -> AsyncGenerator[bytes, None]:
        """
        Exports all data stored on the TSE as a TAR archive, yielding it chunk by chunk.

        offset is the position within the complete archive to start at, 0 exports everything.
        Raises if the export could not be completed, the yielded data is incomplete then.
        """
        raise NotImplementedError()

    @abc.abstractmethod
    def get_master_data(self) -> TSEMasterData:
        """
        Returns TSE master data like serial, hashalgo, timeformat...
        """
        raise NotImplementedError()

    @abc.abstractmethod
    def is_stop_set(self) -> bool:
        """
        Returns TSE handler service stop status, true if stopped
        """
        raise NotImplementedError()

    @abc.abstractmethod
    def __str__(self):
        raise NotImplementedError()
