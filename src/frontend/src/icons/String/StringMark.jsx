import { useId } from "react";

// The wrap arcs are circles centred on the viewBox origin and clipped to the
// ball, so they bow toward the top-left like thread wound around a ball.
const WRAP_RADII = [58, 64.5, 71, 77.5, 84, 90.5, 97, 103.5, 110, 116.5];

const StringMark = (props) => {
  // Unique ids keep each rendered copy's gradient and clip path its own.
  const id = useId();
  const gradient = `url(#${id}-gradient)`;

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="1em"
      height="1em"
      fill="none"
      viewBox="0 0 128 128"
      {...props}
    >
      <defs>
        <linearGradient
          id={`${id}-gradient`}
          x1="0"
          y1="24"
          x2="128"
          y2="104"
          gradientUnits="userSpaceOnUse"
        >
          <stop offset="0" stopColor="#2E97FA" />
          <stop offset="1" stopColor="#1113DF" />
        </linearGradient>
        <clipPath id={`${id}-ball`}>
          <circle cx="64" cy="64" r="31.5" />
        </clipPath>
      </defs>
      <circle cx="64" cy="64" r="34" stroke={gradient} strokeWidth="3.4" />
      <g clipPath={`url(#${id}-ball)`} stroke={gradient} strokeWidth="2.6">
        {WRAP_RADII.map((r) => (
          <circle key={r} cx="0" cy="0" r={r} />
        ))}
      </g>
      <path
        d="M 88 22.43 A 48 48 0 1 0 111.12 73.16"
        stroke={gradient}
        strokeWidth="3.8"
        strokeLinecap="round"
      />
      <circle cx="100.3" cy="34.5" r="4.6" fill={gradient} />
      <circle cx="110.8" cy="62.3" r="2.4" fill={gradient} />
    </svg>
  );
};

export default StringMark;
