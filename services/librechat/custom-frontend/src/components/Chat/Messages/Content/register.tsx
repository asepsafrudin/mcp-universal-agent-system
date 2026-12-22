import { setAppContentParts } from './Parts/slots';
import ContentParts from './ContentParts';

/** Fills the parts host's content slot with our hoisted ContentParts wrapper and app slots. */
setAppContentParts((props) => <ContentParts {...props} />);
