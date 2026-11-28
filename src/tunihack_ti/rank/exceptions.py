class DuplicateFamilyError(ValueError):
    """`families.yaml` names the same family twice."""


class UnknownLikelihoodSourceError(LookupError):
    """Settings name a likelihood source that is not registered."""
