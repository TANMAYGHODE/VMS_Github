// WebRTCStream.js
import React from 'react';

const WebRTCStream = React.memo(({ url }) => {
  return (
    <iframe
      title="webrtc-stream"
      src={url}
      className="webrtc-frame"
      allow="autoplay; fullscreen"
      style={{
        width: '100%',
        height: '500px',
        border: 'none',
        borderRadius: '10px',
      }}
    ></iframe>
  );
});

export default WebRTCStream;
